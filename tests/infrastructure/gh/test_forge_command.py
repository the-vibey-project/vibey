# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh forge`: the forge operations a workflow step runs in place of `gh` (#2641).

Each verb is driven through the real command line and the real GitHub adapter; only the
process that would run `gh` is scripted, so the argv asserted here is the argv that runs.
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from tests.fakes.gh_cli import StandIn
from vibey.cli.gh.contracts.cli_services import CliServices
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


class ScriptedGh(GhTransport):
    """Answers each `gh` call with the next scripted `(returncode, stdout, stderr)`."""

    answers: list[tuple[int, str, str]]
    calls: list[list[str]]

    def __init__(self, *answers: tuple[int, str, str]) -> None:
        super().__init__()
        object.__setattr__(self, "answers", list(answers))
        object.__setattr__(self, "calls", [])

    def run(
        self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(args))
        code, out, err = self.answers.pop(0)
        return subprocess.CompletedProcess(["gh", *args], code, out, err)


@pytest.fixture(autouse=True)
def _config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)


def forge_run(gh: ScriptedGh, *argv: str) -> int:
    def automation(cfg: GhConfig | None = None, *, retry: object = None) -> GitHubForge:
        root = InfrastructureGhConfig.find_root()
        return GitHubForge(root=root, repository="o/r", transport=gh)

    services = CliServices(forge_selector=StandIn.over(ForgeSelector, automation=automation))
    return Cli.main(["forge", *argv], services=services)


OK = (0, "", "")
FAILED = (1, "", "HTTP 403: forbidden")


@pytest.mark.parametrize(
    ("field", "printed"),
    [("headRefOid", "abc\n"), ("isCrossRepository", "false\n")],
)
def test_view_prints_one_bare_field(
    field: str, printed: str, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = ScriptedGh((0, '{"headRefOid": "abc", "isCrossRepository": false}', ""))
    assert forge_run(gh, "change-request", "view", "7", "--field", field) == 0
    assert capsys.readouterr().out == printed
    assert gh.calls[0][:5] == ["pr", "view", "7", "--repo", "o/r"]


def test_view_prints_every_fact_without_a_field(capsys: pytest.CaptureFixture[str]) -> None:
    gh = ScriptedGh((0, '{"state": "OPEN"}', ""))
    assert forge_run(gh, "change-request", "view", "7", "--repo", "a/b") == 0
    assert capsys.readouterr().out == '{"state": "OPEN"}\n'
    assert gh.calls[0][3:5] == ["--repo", "a/b"]


def test_view_asks_the_forge_for_the_one_field_it_prints() -> None:
    """A narrow question needs no more permission than its field (#138)."""
    gh = ScriptedGh((0, '{"headRefOid": "abc"}', ""))
    assert forge_run(gh, "change-request", "view", "7", "--field", "headRefOid") == 0
    assert gh.calls[0][5:] == ["--json", "headRefOid"]


@pytest.mark.parametrize("answer", [FAILED, (0, "{}", "")])
def test_view_never_prints_an_unanswered_question(
    answer: tuple[int, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    gh = ScriptedGh(answer, answer, answer, answer, answer)
    assert forge_run(gh, "change-request", "view", "7", "--field", "state") == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("vibey-gh: forge: ")


def test_issue_view_prints_a_field(capsys: pytest.CaptureFixture[str]) -> None:
    gh = ScriptedGh((0, '{"title": "A bug"}', ""))
    assert forge_run(gh, "issue", "view", "3", "--field", "title") == 0
    assert capsys.readouterr().out == "A bug\n"


BRANCHES = (
    '[{"number": 4, "headRefName": "feat/x", "isCrossRepository": true},'
    ' {"number": 5, "headRefName": "feat/x", "isCrossRepository": false}]'
)


def test_find_takes_the_open_request_from_this_repository(
    capsys: pytest.CaptureFixture[str],
) -> None:
    gh = ScriptedGh((0, BRANCHES, ""))
    assert forge_run(gh, "change-request", "find", "--head", "feat/x") == 0
    assert capsys.readouterr().out == "5\n"


def test_find_prints_nothing_when_there_is_none(capsys: pytest.CaptureFixture[str]) -> None:
    gh = ScriptedGh((0, BRANCHES, ""))
    assert forge_run(gh, "change-request", "find", "--head", "feat/y") == 0
    assert capsys.readouterr().out == ""


def test_find_refuses_to_call_a_cut_listing_empty(capsys: pytest.CaptureFixture[str]) -> None:
    gh = ScriptedGh((0, BRANCHES, ""))
    assert forge_run(gh, "change-request", "find", "--head", "feat/y", "--limit", "2") == 1
    assert "raise --limit" in capsys.readouterr().err


def test_find_with_a_base_asks_for_that_pair(capsys: pytest.CaptureFixture[str]) -> None:
    gh = ScriptedGh((0, "9\n", ""))
    assert forge_run(gh, "change-request", "find", "--head", "h", "--base", "develop") == 0
    assert capsys.readouterr().out == "9\n"
    assert "develop" in gh.calls[0]


def test_find_reports_a_listing_it_could_not_read() -> None:
    assert forge_run(ScriptedGh(*[FAILED] * 5), "change-request", "find", "--head", "h") == 1


def test_create_prints_the_new_number(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    body = tmp_path / "body.md"
    body.write_text("why\n", encoding="utf-8")
    gh = ScriptedGh((0, "https://github.com/o/r/pull/12\n", ""))
    argv = ["change-request", "create", "--base", "develop", "--head", "h", "--title", "t"]
    assert forge_run(gh, *argv, "--body-file", str(body)) == 0
    assert capsys.readouterr().out == "12\n"
    assert "why\n" in gh.calls[0]


def test_create_runs_once_when_refused() -> None:
    gh = ScriptedGh((1, "", "HTTP 504"))
    argv = ["change-request", "create", "--base", "b", "--head", "h", "--title", "t"]
    assert forge_run(gh, *argv, "--body", "x") == 1
    assert len(gh.calls) == 1


def test_changed_paths_prints_one_per_line(capsys: pytest.CaptureFixture[str]) -> None:
    listing = '[{"filename": "new.py", "previous_filename": "old.py"}]'
    assert forge_run(ScriptedGh((0, listing, "")), "change-request", "changed-paths", "7") == 0
    assert set(capsys.readouterr().out.splitlines()) == {"new.py", "old.py"}


def test_changed_paths_reports_a_refusal() -> None:
    gh = ScriptedGh(*[FAILED] * 5)
    assert forge_run(gh, "change-request", "changed-paths", "7") == 1


@pytest.mark.parametrize(("noun", "gh_noun"), [("change-request", "pr"), ("issue", "issue")])
def test_comment_posts_the_body(noun: str, gh_noun: str) -> None:
    gh = ScriptedGh(OK)
    assert forge_run(gh, noun, "comment", "7", "--body", "hello") == 0
    assert gh.calls[0][:2] == [gh_noun, "comment"]
    assert "hello" in gh.calls[0]


@pytest.mark.parametrize(
    ("noun", "existing"),
    [("change-request", "<!-- m -->"), ("issue", '[{"body": "<!-- m -->"}]')],
)
def test_comment_once_skips_a_marker_already_there(noun: str, existing: str) -> None:
    gh = ScriptedGh((0, existing, ""))
    argv = [noun, "comment", "7", "--body", "<!-- m --> x", "--once", "<!-- m -->"]
    assert forge_run(gh, *argv) == 0
    assert len(gh.calls) == 1


@pytest.mark.parametrize("noun", ["change-request", "issue"])
def test_comment_once_posts_when_the_marker_is_absent(noun: str) -> None:
    gh = ScriptedGh((0, "[]" if noun == "issue" else "other", ""), OK)
    assert forge_run(gh, noun, "comment", "7", "--body", "b", "--once", "<!-- m -->") == 0
    assert gh.calls[-1][:2] == ["pr" if noun == "change-request" else "issue", "comment"]


@pytest.mark.parametrize("noun", ["change-request", "issue"])
def test_comment_once_does_not_post_over_an_unread_thread(noun: str) -> None:
    gh = ScriptedGh((1, "", "HTTP 403: forbidden"))
    assert forge_run(gh, noun, "comment", "7", "--body", "b", "--once", "m") == 1
    assert len(gh.calls) == 1


def test_change_request_label_removes_then_adds() -> None:
    gh = ScriptedGh(OK, OK)
    assert forge_run(gh, "change-request", "label", "7", "--add", "a", "--remove", "r") == 0
    assert [call[-2:] for call in gh.calls] == [["--remove-label", "r"], ["--add-label", "a"]]


@pytest.mark.parametrize("flag", ["--add", "--remove"])
def test_change_request_label_reports_a_refusal(flag: str) -> None:
    gh = ScriptedGh((1, "", "no such label"))
    assert forge_run(gh, "change-request", "label", "7", flag, "a") == 1


def test_issue_label_edits_in_one_call() -> None:
    gh = ScriptedGh(OK)
    assert forge_run(gh, "issue", "label", "7", "--add", "a", "--remove", "r") == 0
    assert gh.calls[0][:3] == ["issue", "edit", "7"]
    assert gh.calls[0][-4:] == ["--remove-label", "r", "--add-label", "a"]


def test_label_create_updates_only_when_asked() -> None:
    gh = ScriptedGh(OK, (1, "", "already exists"))
    argv = ["label", "create", "x", "--colour", "D93F0B", "--description", "d"]
    assert forge_run(gh, *argv, "--update") == 0
    assert forge_run(gh, *argv) == 1
    assert "--force" in gh.calls[0]
    assert "--force" not in gh.calls[1]


def test_an_unreadable_body_file_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = ScriptedGh()
    missing = str(tmp_path / "absent")
    assert forge_run(gh, "issue", "comment", "7", "--body-file", missing) == 1
    assert capsys.readouterr().err.startswith("vibey-gh: forge: ")
    assert gh.calls == []
