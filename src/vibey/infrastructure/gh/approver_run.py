# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh approver-run`: the missing trigger of the delegated approver (12.f, ADR-0049).

`.claude/agents/unattended-approver.md` and `python -m vibey.infrastructure.gh.approval_check --approve`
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
`python -m vibey.infrastructure.gh.approval_check`, never this) and it adds no approval power: the only write
the reviewer has is the check's `--approve`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.approval_check import ApprovalCheck
from vibey.infrastructure.gh.config import GhConfig, load_config
from vibey.infrastructure.gh.gh_transport import GhTransport
from vibey.infrastructure.gh.interfaces.approval_check_interface import ApprovalCheckInterface
from vibey.infrastructure.gh.interfaces.approver_run_interface import (
    ApproverRunInterface,
    ReviewerLauncherInterface,
)
from vibey.infrastructure.gh.interfaces.forge_transport_interface import ForgeTransportInterface

__all__ = ["ApproverRun", "ClaudeReviewer"]

_PROG = "vibey-gh approver-run"
DEFAULT_CONFIG_DIR = "~/.config/gh-approver"
DEFAULT_LEDGER = "~/.local/state/vibey/approver-runs.jsonl"
DEFAULT_COMMAND = "claude"
DEFAULT_TIMEOUT = 1800
# What the reviewer may run: a SUBSET of what `.claude/agents/unattended-approver.md` grants.
# The agent's `git log/diff/show` are left out on purpose: `git diff --output=FILE` writes
# anywhere, and `gh pr diff` already shows the exact head's diff.
ALLOWED_TOOLS = (
    "Read",
    "Glob",
    "Grep",
    "Bash(gh pr view:*)",
    "Bash(gh pr diff:*)",
    "Bash(gh pr checks:*)",
)
# The check, and the approval it can submit, only for the pull request this reviewer was
# started for: a prompt-injected reviewer cannot approve a different one. The space before the
# wildcard keeps `5` from matching `50`.
CHECK_FORMS = (
    "Bash(python -m vibey.infrastructure.gh.approval_check {number} *)",
    "Bash(uv run python -m vibey.infrastructure.gh.approval_check {number} *)",
)
# Where the credentials live. A reviewer reads untrusted diff text and must not be talked into
# reading the approver's own login, the operator's, or any key store. Run it from a checkout
# of the integration branch, ideally under an account that holds nothing else.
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
# The reviewer reads untrusted diff text, so it inherits an ALLOWLIST, never the whole
# environment: nothing it could be talked into printing (cloud keys, other tokens) reaches it.
# The subscription login is the CLI's own (keychain or `~/.claude`), found through HOME; an
# OAuth token supplied by the operator for the CLI is passed through by name.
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
# Billing is the subscription's (ADR-0107): the API credentials are present and blank.
_BLANKED = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
# Only the verdict block is kept (the agent's own format), never the whole transcript, and
# anything shaped like a credential is redacted from it before it is printed or recorded.
_OUTPUT_KEPT = 2000
_VERDICT_LINE = re.compile(r"^\s*(VERDICT|AUTHORSHIP|CHECKED|NOT CHECKED|BASIS):", re.IGNORECASE)
_SECRETS = re.compile(
    r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}"
    r"|AKIA[0-9A-Z]{12,}|xox[abprs]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_.-]+)"
)


class ClaudeReviewer(ReviewerLauncherInterface):
    """Implements `ReviewerLauncherInterface` with the Claude Code CLI as the approver agent."""

    def __init__(
        self,
        *,
        root: Path,
        env: Mapping[str, str],
        command: str = DEFAULT_COMMAND,
        timeout: int = DEFAULT_TIMEOUT,
        run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    ) -> None:
        self._root = root
        self._env = dict(env)
        self._command = command
        self._timeout = timeout
        self._run = run

    @staticmethod
    def prompt(number: int, head: str, marker: str) -> str:
        return (
            f"Review pull request #{number}, pinned to head {head}. Follow your agent "
            "definition exactly: run the approval check first, always as "
            f"`python -m vibey.infrastructure.gh.approval_check {number} --head {head}` (the only form you "
            "are permitted), and obey its exit code, refuse "
            "if you wrote any of the diff, review only then, and approve only through "
            f"`python -m vibey.infrastructure.gh.approval_check {number} --head {head} --approve --body ...` "
            "with a verdict block that names what you checked and what you could not. The "
            f"approval body MUST begin with the line `{marker}`."
        )

    def argv(self, number: int, head: str, marker: str = "approver-run:-") -> list[str]:
        return [
            self._command,
            "-p",
            self.prompt(number, head, marker),
            # Anything not on the allowlist is refused, not asked about; no MCP server but
            # none is loaded at all.
            "--permission-mode",
            "dontAsk",
            "--strict-mcp-config",
            "--agent",
            "unattended-approver",
            "--allowedTools",
            ",".join((*ALLOWED_TOOLS, *(f.format(number=number) for f in CHECK_FORMS))),
            "--disallowedTools",
            ",".join(DENIED_TOOLS),
        ]

    def launch(self, number: int, head: str, marker: str) -> tuple[int, str]:
        try:
            done = self._run(
                self.argv(number, head, marker),
                cwd=self._root,
                env=self._env,
                capture_output=True,
                text=True,
                timeout=self._timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return 1, f"the reviewer could not run: {exc}"
        return done.returncode, (done.stdout or "") + (done.stderr or "")


@dataclass(frozen=True)
class _Pull:
    number: int
    head: str


class ApproverRun(ApproverRunInterface):
    """Implements `ApproverRunInterface`. Every collaborator is a declared seam."""

    def __init__(
        self,
        *,
        config: Callable[[], GhConfig] = load_config,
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
        self._ledger = ledger or Path(DEFAULT_LEDGER).expanduser()
        self._now = now

    @staticmethod
    def environment(base: Mapping[str, str], config_dir: str) -> dict[str, str]:
        """The environment of everything this command starts: an allowlist of `base`, the
        approver's own `gh` login, no token that would override it, and no API key
        (subscription billing, ADR-0107)."""
        env = {k: v for k, v in base.items() if k in _PASSED}
        env["GH_CONFIG_DIR"] = str(Path(config_dir).expanduser())
        for name in _BLANKED:
            env[name] = ""
        return env

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        parser.add_argument("--dry-run", action="store_true", help="judge only; start no reviewer")
        parser.add_argument(
            "--approver-config-dir",
            default=DEFAULT_CONFIG_DIR,
            help="GH_CONFIG_DIR holding the approver account's own login",
        )
        parser.add_argument("--ledger", default=DEFAULT_LEDGER, help="JSON-lines outcome record")
        parser.add_argument("--reviewer-command", default=DEFAULT_COMMAND)
        parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        env = cls.environment(os.environ, args.approver_config_dir)
        os.environ.clear()
        os.environ.update(env)
        root = load_config().root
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
            print(f"{_PROG}: open pull requests could not be read ({problem})", file=sys.stdout)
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
        lines = [ln for ln in text.splitlines() if _VERDICT_LINE.match(ln)]
        return _SECRETS.sub("[redacted]", "\n".join(lines))[:_OUTPUT_KEPT] or "no verdict block"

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
        print(f"{_PROG}: #{pull.number} at {pull.head}: {outcome}: {detail}", file=sys.stdout)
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
