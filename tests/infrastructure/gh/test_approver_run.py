# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh approver-run`: the trigger the delegated approver never had (12.f, ADR-0049).

The forge, the check, the reviewer process and the clock are replaced at declared seams, never
by patching an import (9.b). The properties held: a pull request the grant refuses starts no
model; a head already reviewed or withheld is not reviewed twice; the outcome is read from the
forge rather than from the reviewer; the reviewer's environment carries the approver's login
and no API key.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import vibey.infrastructure.gh.services.approver_run as approver_run
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models._pull import _Pull
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.approver_run import ApproverRun
from vibey.infrastructure.gh.services.claude_reviewer import ClaudeReviewer
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.approver_run_interface import ApproverRunInterface
from vibey.infrastructure.gh.services.interfaces.reviewer_launcher_interface import (
    ReviewerLauncherInterface,
)

HEAD = "a" * 40
APPROVER = "vibey-approver"


class Verdict:
    def __init__(self, refusals: tuple[str, ...]) -> None:
        self.refusals = refusals
        self.number = 0
        self.head = HEAD

    @property
    def granted(self) -> bool:
        return not self.refusals

    def report(self) -> str:
        return ""


class Check:
    def __init__(self, refusals: dict[int, tuple[str, ...]] | None = None) -> None:
        self.refusals = refusals or {}
        self.asked: list[tuple[int, str | None]] = []

    def evaluate(self, number: int, head: str | None = None) -> Verdict:
        self.asked.append((number, head))
        return Verdict(self.refusals.get(number, ()))

    def run(self, *_: Any, **__: Any) -> int:  # pragma: no cover - not used here
        return 0


class Transport:
    """A forge table: `pulls`, and per-PR `reviews`, mutated by the reviewer fake."""

    def __init__(self, pulls: Any, reviews: dict[int, list[dict[str, Any]]] | None = None) -> None:
        self.pulls = pulls
        self.reviews = reviews or {}
        self.login: Any = {"login": APPROVER}
        self.review_problem = ""

    def survey(self, args: Any, **_: Any) -> tuple[Any, str]:
        args = list(args)
        if args[:2] == ["pr", "list"]:
            if isinstance(self.pulls, str):
                return [], self.pulls
            return self.pulls, ""
        if args[:2] == ["api", "user"]:
            return (self.login, "") if self.login else ({}, "HTTP 401")
        if args[:2] == ["pr", "view"]:
            if self.review_problem:
                return {}, self.review_problem
            return {"reviews": self.reviews.get(int(args[2]), [])}, ""
        raise AssertionError(args)

    def json(self, *_: Any, **__: Any) -> Any:  # pragma: no cover
        raise AssertionError

    def probe(self, *_: Any, **__: Any) -> Any:  # pragma: no cover
        raise AssertionError

    def run(self, *_: Any, **__: Any) -> Any:  # pragma: no cover
        raise AssertionError


class Reviewer:
    def __init__(self, transport: Transport, approve: bool, code: int = 0) -> None:
        self.transport = transport
        self.approve = approve
        self.code = code
        self.marked = True
        self.launched: list[tuple[int, str]] = []

    def launch(self, number: int, head: str, marker: str) -> tuple[int, str]:
        self.launched.append((number, head))
        if self.approve:
            self.transport.reviews[number] = [
                {
                    "author": {"login": APPROVER},
                    "state": "APPROVED",
                    "commit": {"oid": head},
                    "body": f"{marker}\nVERDICT: approved" if self.marked else "VERDICT: approved",
                }
            ]
        return self.code, "VERDICT: approved" if self.approve else "VERDICT: withheld"


def make(
    tmp_path: Path,
    pulls: Any,
    *,
    check: Check | None = None,
    approve: bool = True,
    code: int = 0,
    reviewer: Any = "default",
) -> tuple[ApproverRun, Transport, Reviewer, Check]:
    transport = Transport(pulls)
    check = check or Check()
    launcher = Reviewer(transport, approve, code)
    run = ApproverRun(
        config=lambda: GhConfig(root=tmp_path),
        transport=transport,
        check=check,
        reviewer=launcher if reviewer == "default" else reviewer,
        ledger=tmp_path / "ledger.jsonl",
        now=lambda: datetime(2026, 12, 19, tzinfo=UTC),
    )
    return run, transport, launcher, check


PULLS = [{"number": 5, "headRefOid": HEAD}]


def test_interfaces_are_satisfied(tmp_path: Path) -> None:
    run, _, launcher, _ = make(tmp_path, PULLS)
    assert isinstance(run, ApproverRunInterface)
    assert isinstance(launcher, ReviewerLauncherInterface)
    assert isinstance(ClaudeReviewer(root=tmp_path, env={}), ReviewerLauncherInterface)


def test_eligible_pull_is_reviewed_and_approval_is_read_from_the_forge(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run, _, launcher, check = make(tmp_path, PULLS)
    assert run.run() == 0
    assert launcher.launched == [(5, HEAD)]
    assert check.asked == [(5, HEAD)]
    assert "#5 at " + HEAD + ": approved" in capsys.readouterr().out
    record = json.loads((tmp_path / "ledger.jsonl").read_text().splitlines()[0])
    assert record["outcome"] == "approved" and record["pr"] == 5 and record["head"] == HEAD


def test_a_refused_pull_request_starts_no_reviewer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run, _, launcher, _ = make(tmp_path, PULLS, check=Check({5: ("forbidden path: x",)}))
    assert run.run() == 0
    assert launcher.launched == []
    assert "refused: forbidden path: x" in capsys.readouterr().out


def test_a_reviewer_that_says_approved_but_left_no_review_is_withheld(tmp_path: Path) -> None:
    run, _, launcher, _ = make(tmp_path, PULLS, approve=False)
    assert run.run() == 0
    assert json.loads((tmp_path / "ledger.jsonl").read_text())["outcome"] == "withheld"
    # ...and the same head is not reviewed again on the next pass.
    assert run.run() == 0
    assert launcher.launched == [(5, HEAD)]


def test_a_reviewer_that_failed_to_run_is_a_failed_pass(tmp_path: Path) -> None:
    run, _, _, _ = make(tmp_path, PULLS, approve=False, code=1)
    assert run.run() == 1


def test_an_existing_approval_at_the_head_is_skipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run, transport, launcher, _ = make(tmp_path, PULLS)
    transport.reviews[5] = [
        {"author": {"login": APPROVER}, "state": "APPROVED", "commit": {"oid": HEAD}}
    ]
    assert run.run() == 0
    assert launcher.launched == []
    assert "skipped" in capsys.readouterr().out


@pytest.mark.parametrize(
    "review",
    [
        {"author": {"login": "other"}, "state": "APPROVED", "commit": {"oid": HEAD}},
        {"author": {"login": APPROVER}, "state": "COMMENTED", "commit": {"oid": HEAD}},
        {"author": {"login": APPROVER}, "state": "APPROVED", "commit": {"oid": "b" * 40}},
        {"state": "APPROVED"},
    ],
)
def test_only_this_accounts_approval_at_this_head_counts(tmp_path: Path, review: Any) -> None:
    run, transport, launcher, _ = make(tmp_path, PULLS)
    transport.reviews[5] = [review]
    run.run()
    assert launcher.launched == [(5, HEAD)]


def test_dry_run_starts_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run, _, launcher, _ = make(tmp_path, PULLS)
    assert run.run(dry_run=True) == 0
    assert launcher.launched == []
    assert not (tmp_path / "ledger.jsonl").exists()
    assert "eligible: dry run" in capsys.readouterr().out


def test_no_configured_reviewer_is_a_failure(tmp_path: Path) -> None:
    run, _, _, _ = make(tmp_path, PULLS, reviewer=None)
    assert run.run() == 1


def test_unreadable_listing_fails_the_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run, _, _, _ = make(tmp_path, "HTTP 502")
    assert run.run() == 1
    assert "could not be read (HTTP 502)" in capsys.readouterr().out
    run, _, _, _ = make(tmp_path, {"not": "a list"})
    assert run.run() == 1


def test_unknown_account_or_unreadable_reviews_never_count_as_reviewed(tmp_path: Path) -> None:
    run, transport, launcher, _ = make(tmp_path, PULLS)
    transport.login = {}
    run.run()
    assert len(launcher.launched) == 1
    transport.login = {"login": APPROVER}
    transport.review_problem = "HTTP 500"
    assert run._reviewed(GhConfig(root=tmp_path), _Pull(9, HEAD), APPROVER) is False


def test_a_damaged_ledger_line_is_ignored_and_a_missing_ledger_is_empty(tmp_path: Path) -> None:
    run, _, launcher, _ = make(tmp_path, PULLS)
    (tmp_path / "ledger.jsonl").write_text("not json\n" + json.dumps({"pr": 5}) + "\n")
    run.run()
    assert launcher.launched == [(5, HEAD)]


def test_environment_is_an_allowlist_with_the_approvers_login_and_no_api_key() -> None:
    env = ApproverRun.environment(
        {
            "GH_TOKEN": "x",
            "GITHUB_TOKEN": "y",
            "ANTHROPIC_API_KEY": "k",
            "AWS_SECRET_ACCESS_KEY": "s",
            "PATH": "/bin",
            "HOME": "/h",
        },
        "~/.config/gh-approver",
    )
    assert set(env) == {
        "PATH",
        "HOME",
        "GH_CONFIG_DIR",
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
    }
    assert env["ANTHROPIC_API_KEY"] == "" and env["ANTHROPIC_AUTH_TOKEN"] == ""
    assert env["GH_CONFIG_DIR"].endswith("/.config/gh-approver") and "~" not in env["GH_CONFIG_DIR"]


def test_reviewer_argv_is_the_agent_with_a_subset_of_the_agents_tools(tmp_path: Path) -> None:
    argv = ClaudeReviewer(root=tmp_path, env={}).argv(5, HEAD, "approver-run:m")
    assert argv[:2] == ["claude", "-p"]
    assert argv[argv.index("--agent") + 1] == "unattended-approver"
    assert f"--head {HEAD}" in argv[2] and "#5" in argv[2]
    granted = argv[argv.index("--allowedTools") + 1].split(",")
    agent = (
        Path(__file__).resolve().parents[3] / ".claude/agents/unattended-approver.md"
    ).read_text()
    tools_line = next(ln for ln in agent.splitlines() if ln.startswith("tools:"))
    allowed = {t.strip() for t in tools_line.removeprefix("tools:").split(", ")}
    fixed = [t for t in granted if "approval_check" not in t]
    assert set(fixed) <= allowed
    # `git diff --output=FILE` writes anywhere; the diff comes from `gh pr diff`.
    assert not any("git" in t or "gh api" in t or "gh pr review" in t for t in granted)
    assert "Bash(gh pr diff:*)" in granted


def test_the_check_is_granted_only_for_the_pull_request_the_reviewer_was_started_for(
    tmp_path: Path,
) -> None:
    argv = ClaudeReviewer(root=tmp_path, env={}).argv(5, HEAD, "approver-run:m")
    granted = argv[argv.index("--allowedTools") + 1].split(",")
    checks = [t for t in granted if "approval_check" in t]
    assert checks == [
        "Bash(python -m vibey.infrastructure.gh.services.approval_check 5 *)",
        "Bash(uv run python -m vibey.infrastructure.gh.services.approval_check 5 *)",
    ]


def test_the_reviewer_is_denied_the_credential_stores(tmp_path: Path) -> None:
    argv = ClaudeReviewer(root=tmp_path, env={}).argv(5, HEAD, "approver-run:m")
    denied = argv[argv.index("--disallowedTools") + 1].split(",")
    for store in ("~/.config/", "~/.claude/", "~/.ssh/", "~/.aws/"):
        assert any(store in d for d in denied)


def test_reviewer_launch_runs_in_the_root_with_the_given_environment(tmp_path: Path) -> None:
    seen: dict[str, Any] = {}

    def fake(argv: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        seen.update(kw, argv=argv)
        return subprocess.CompletedProcess(argv, 3, stdout="out", stderr="err")

    reviewer = ClaudeReviewer(root=tmp_path, env={"A": "b"}, timeout=9, run=fake)
    assert reviewer.launch(5, HEAD, "m") == (3, "outerr")
    assert seen["cwd"] == tmp_path and seen["env"] == {"A": "b"} and seen["timeout"] == 9


@pytest.mark.parametrize("exc", [OSError("no claude"), subprocess.TimeoutExpired("claude", 1)])
def test_reviewer_that_cannot_run_is_a_failure_not_an_approval(
    tmp_path: Path, exc: Exception
) -> None:
    def boom(*_: Any, **__: Any) -> Any:
        raise exc

    code, text = ClaudeReviewer(root=tmp_path, env={}, run=boom).launch(5, HEAD, "m")
    assert code == 1 and "could not run" in text


def test_cli_registers_the_command_and_dispatch_wires_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parser = argparse.ArgumentParser()
    args = ApproverRun.declare(parser).parse_args(["--dry-run", "--ledger", str(tmp_path / "l")])
    assert args.dry_run and args.reviewer_command == "claude"
    seen: dict[str, Any] = {}

    class Stub(ApproverRun):
        def run(self, dry_run: bool = False) -> int:
            seen["dry"] = dry_run
            return 0

    monkeypatch.setattr(InfrastructureGhConfig, "load_config", lambda: GhConfig(root=tmp_path))
    monkeypatch.setattr(approver_run, "ApproverRun", Stub)
    monkeypatch.setattr("os.environ", {"GH_TOKEN": "x"})
    assert Stub.dispatch(args) == 0
    assert seen["dry"] is True
    import os

    assert "GH_TOKEN" not in os.environ and "GH_CONFIG_DIR" in os.environ
    assert Cli.main is not None


def test_an_approval_without_this_launchs_marker_is_not_counted(tmp_path: Path) -> None:
    run, _, launcher, _ = make(tmp_path, PULLS)
    launcher.marked = False
    run.run()
    assert json.loads((tmp_path / "ledger.jsonl").read_text())["outcome"] == "withheld"


def test_the_ledger_keeps_only_the_redacted_verdict_block(tmp_path: Path) -> None:
    text = (
        "chatter ghp_" + "a" * 30 + "\nVERDICT: approved\nCHECKED: saw "
        "github_pat_" + "b" * 30 + "\nNOT CHECKED: runtime\nmore chatter"
    )
    out = ApproverRun.verdict(text)
    assert out.splitlines()[0] == "VERDICT: approved" and "chatter" not in out
    assert "ghp_" not in out and "github_pat_" not in out and "[redacted]" in out
    assert ApproverRun.verdict("nothing useful here") == "no verdict block"


def test_the_prompt_demands_the_marker_and_flags_seal_the_reviewer(tmp_path: Path) -> None:
    argv = ClaudeReviewer(root=tmp_path, env={}).argv(5, HEAD, "approver-run:m")
    assert "begin with the line `approver-run:m`" in argv[2]
    assert argv[argv.index("--permission-mode") + 1] == "dontAsk"
    assert "--strict-mcp-config" in argv
