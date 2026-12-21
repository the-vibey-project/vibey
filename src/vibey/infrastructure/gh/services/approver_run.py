# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh approver-run`: the missing trigger of the delegated approver (12.f, ADR-0049).

`.claude/agents/unattended-approver.md` and `python -m vibey.infrastructure.gh.services.approval_check --approve`
existed, and nothing ever started them: pull requests sat green and unreviewed until the
operator merged them by hand. This is the one thing that starts them.

One pass, per open pull request:

1. `approval_check` judges it, as the approver account. A refusal costs nothing: no model is
   started for a pull request the grant already refuses (12.d -- the refusal is the result).
2. A head this approver already reviewed, or already withheld on (the ledger), is skipped: a
   re-run never spends the subscription twice on the same commit.
3. Otherwise ONE fresh Claude Code CLI process (the `claudeloop` engine, subscription
   billing -- the API key is blanked, ADR-0107) is started as the `unattended-approver`
   agent with the approver's own `gh` login. The reviewer is a new process with no authorship
   of the diff; the account check and the agent's own rule keep it independent of the author.
4. The outcome is read back from the forge, never from the reviewer's say-so: approved only
   if the forge now holds an APPROVED review by this account pinned to that head.

This module is orchestration. It is not on the approver's trust path (the approver runs
`python -m vibey.infrastructure.gh.services.approval_check`, never this) and it adds no approval power: the only write
the reviewer has is the check's `--approve`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models._pull import _Pull
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.approval_check import ApprovalCheck
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.approval_check_interface import (
    ApprovalCheckInterface,
)
from vibey.infrastructure.gh.services.interfaces.approver_run_interface import ApproverRunInterface
from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.reviewer_launcher_interface import (
    ReviewerLauncherInterface,
)


class ApproverRun(ApproverRunInterface):
    """Implements `ApproverRunInterface`. Every collaborator is a declared seam."""

    _PROG = "vibey-gh approver-run"

    DEFAULT_CONFIG_DIR = "~/.config/gh-approver"

    DEFAULT_LEDGER = "~/.local/state/vibey/approver-runs.jsonl"

    DEFAULT_COMMAND = "claude"

    DEFAULT_TIMEOUT = 1800

    ALLOWED_TOOLS = (
        "Read",
        "Glob",
        "Grep",
        "Bash(gh pr view:*)",
        "Bash(gh pr diff:*)",
        "Bash(gh pr checks:*)",
    )

    CHECK_FORMS = (
        "Bash(python -m vibey.infrastructure.gh.services.approval_check {number} *)",
        "Bash(uv run python -m vibey.infrastructure.gh.services.approval_check {number} *)",
    )

    DENIED_TOOLS = (
        "Read(~/.config/**)",
        "Read(~/.claude/**)",
        "Read(~/.ssh/**)",
        "Read(~/.aws/**)",
        "Read(~/.gnupg/**)",
        "Read(~/.netrc)",
        "Grep(~/.config/**)",
        "Grep(~/.claude/**)",
        "Glob(~/.config/**)",
        "Glob(~/.claude/**)",
    )

    _PASSED = (
        "PATH",
        "HOME",
        "USER",
        "LOGNAME",
        "SHELL",
        "LANG",
        "LC_ALL",
        "TERM",
        "TMPDIR",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "XDG_CONFIG_HOME",
        "XDG_STATE_HOME",
        "XDG_CACHE_HOME",
    )

    _BLANKED = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")

    _OUTPUT_KEPT = 2000

    _VERDICT_LINE = re.compile(
        r"^\s*(VERDICT|AUTHORSHIP|CHECKED|NOT CHECKED|BASIS):", re.IGNORECASE
    )

    _SECRETS = re.compile(
        r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}"
        r"|AKIA[0-9A-Z]{12,}|xox[abprs]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_.-]+)"
    )

    def __init__(
        self,
        *,
        config: Callable[[], GhConfig] = InfrastructureGhConfig.load_config,
        transport: ForgeTransportInterface | None = None,
        check: ApprovalCheckInterface | None = None,
        reviewer: ReviewerLauncherInterface | None = None,
        ledger: Path | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._config = config
        self._transport: ForgeTransportInterface = transport or GhTransport()
        self._check: ApprovalCheckInterface = check or ApprovalCheck()
        self._reviewer = reviewer
        self._ledger = ledger or Path(ApproverRun.DEFAULT_LEDGER).expanduser()
        self._now = now

    @staticmethod
    def environment(base: Mapping[str, str], config_dir: str) -> dict[str, str]:
        """The environment of everything this command starts: an allowlist of `base`, the
        approver's own `gh` login, no token that would override it, and no API key
        (subscription billing, ADR-0107)."""
        env = {k: v for k, v in base.items() if k in ApproverRun._PASSED}
        env["GH_CONFIG_DIR"] = str(Path(config_dir).expanduser())
        for name in ApproverRun._BLANKED:
            env[name] = ""
        return env

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument("--dry-run", action="store_true", help="judge only; start no reviewer")
        parser.add_argument(
            "--approver-config-dir",
            default=ApproverRun.DEFAULT_CONFIG_DIR,
            help="GH_CONFIG_DIR holding the approver account's own login",
        )
        parser.add_argument(
            "--ledger", default=ApproverRun.DEFAULT_LEDGER, help="JSON-lines outcome record"
        )
        parser.add_argument("--reviewer-command", default=ApproverRun.DEFAULT_COMMAND)
        parser.add_argument("--timeout", type=int, default=ApproverRun.DEFAULT_TIMEOUT)
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        from vibey.infrastructure.gh.services.claude_reviewer import ClaudeReviewer

        env = cls.environment(os.environ, args.approver_config_dir)
        os.environ.clear()
        os.environ.update(env)
        root = InfrastructureGhConfig.load_config().root
        reviewer = ClaudeReviewer(
            root=root, env=env, command=args.reviewer_command, timeout=args.timeout
        )
        run = cls(reviewer=reviewer, ledger=Path(args.ledger).expanduser())
        return run.run(dry_run=args.dry_run)

    # ------------------------------------------------------------------------------ pass

    def run(self, dry_run: bool = False) -> int:
        cfg = self._config()
        pulls, problem = self._open_pulls(cfg)
        if problem:
            print(
                f"{ApproverRun._PROG}: open pull requests could not be read ({problem})",
                file=sys.stdout,
            )
            return 1
        login = self._login(cfg)
        seen = self._ledger_heads()
        status = 0
        for pull in pulls:
            status |= self._one(cfg, pull, login, seen, dry_run)
        return status

    def _one(
        self, cfg: GhConfig, pull: _Pull, login: str, seen: set[tuple[int, str]], dry_run: bool
    ) -> int:
        verdict = self._check.evaluate(pull.number, pull.head)
        if not verdict.granted:
            self._say(pull, "refused", "; ".join(verdict.refusals))
            return 0
        if (pull.number, pull.head) in seen or self._reviewed(cfg, pull, login):
            self._say(pull, "skipped", "already reviewed at this head")
            return 0
        if dry_run:
            self._say(pull, "eligible", "dry run: no reviewer started")
            return 0
        if self._reviewer is None:
            self._say(pull, "failed", "no reviewer is configured")
            return 1
        marker = f"approver-run:{uuid.uuid4().hex}"
        code, text = self._reviewer.launch(pull.number, pull.head, marker)
        # Counted only when the approval carries this launch's marker: that is what an
        # approval submitted through `approval_check --approve` with the prompt's body has,
        # and what one made any other way would not.
        approved = self._reviewed(cfg, pull, login, marker)
        outcome = "approved" if approved else "withheld"
        self._say(pull, outcome, self.verdict(text), record=True)
        # A reviewer that failed to run says so; one that ran and withheld is a result.
        return 1 if code != 0 and not approved else 0

    # ------------------------------------------------------------------------------ reads

    def _open_pulls(self, cfg: GhConfig) -> tuple[list[_Pull], str]:
        answer, problem = self._transport.survey(
            ["pr", "list", "--state", "open", "--limit", "100", "--json", "number,headRefOid"],
            cwd=cfg.root,
        )
        if problem or not isinstance(answer, list):
            return [], problem or "the forge did not answer with a list"
        return [_Pull(int(p["number"]), str(p["headRefOid"])) for p in answer], ""

    def _login(self, cfg: GhConfig) -> str:
        answer, problem = self._transport.survey(["api", "user"], cwd=cfg.root)
        return "" if problem or not isinstance(answer, dict) else str(answer.get("login") or "")

    @staticmethod
    def verdict(text: str) -> str:
        """The verdict block of the reviewer's output, credential-shaped text redacted."""
        lines = [ln for ln in text.splitlines() if ApproverRun._VERDICT_LINE.match(ln)]
        return (
            ApproverRun._SECRETS.sub("[redacted]", "\n".join(lines))[: ApproverRun._OUTPUT_KEPT]
            or "no verdict block"
        )

    def _reviewed(self, cfg: GhConfig, pull: _Pull, login: str, marker: str = "") -> bool:
        """True when this account holds an APPROVED review pinned to this head -- and, with
        `marker`, whose body carries it. Unreadable and unknown account both read as "not
        reviewed": the check will refuse a stale approval."""
        if not login:
            return False
        answer, problem = self._transport.survey(
            ["pr", "view", str(pull.number), "--json", "reviews"], cwd=cfg.root
        )
        if problem or not isinstance(answer, dict):
            return False
        reviews: Sequence[Any] = answer.get("reviews") or []
        return any(
            (r.get("author") or {}).get("login") == login
            and r.get("state") == "APPROVED"
            and (r.get("commit") or {}).get("oid") == pull.head
            and marker in str(r.get("body") or "")
            for r in reviews
        )

    def _ledger_heads(self) -> set[tuple[int, str]]:
        heads: set[tuple[int, str]] = set()
        try:
            lines = self._ledger.read_text(encoding="utf-8").splitlines()
        except OSError:
            return heads
        for line in lines:
            try:
                rec = json.loads(line)
                heads.add((int(rec["pr"]), str(rec["head"])))
            except (ValueError, KeyError, TypeError):
                continue
        return heads

    # ----------------------------------------------------------------------------- writes

    def _say(self, pull: _Pull, outcome: str, detail: str, *, record: bool = False) -> None:
        print(
            f"{ApproverRun._PROG}: #{pull.number} at {pull.head}: {outcome}: {detail}",
            file=sys.stdout,
        )
        if not record:
            return
        entry = {
            "at": self._now().isoformat(),
            "pr": pull.number,
            "head": pull.head,
            "outcome": outcome,
            "verdict": detail,
        }
        self._ledger.parent.mkdir(parents=True, exist_ok=True)
        with self._ledger.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
