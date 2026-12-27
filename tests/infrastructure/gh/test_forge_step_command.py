# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh forge` verbs for checks, runs, refs, files, releases and settings (#2641).

Each verb is driven through the real command line, the real selector and the real GitHub
classes; only the process that would run `gh` is scripted, so the argv asserted here is the
argv that runs.
"""

from __future__ import annotations

import base64
import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from tests.fakes.gh_cli import StandIn
from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.cli.gh.contracts.cli_services import CliServices
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

NOT_FOUND = (1, "", "gh: Not Found (HTTP 404)")
DOWN = (1, "", "gh: forbidden (HTTP 403)")
OK = (0, "", "")


class ScriptedGh(GhTransport):
    """Answers each `gh` call with the next scripted `(returncode, stdout, stderr)`."""

    answers: list[tuple[int, str, str]]
    calls: list[list[str]]
    inputs: list[str | None]

    def __init__(self, *answers: tuple[int, str, str]) -> None:
        super().__init__()
        object.__setattr__(self, "answers", list(answers))
        object.__setattr__(self, "calls", [])
        object.__setattr__(self, "inputs", [])

    def run(
        self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(args))
        self.inputs.append(stdin)
        code, out, err = self.answers.pop(0)
        return subprocess.CompletedProcess(["gh", *args], code, out, err)


class Missing(ScriptedGh):
    def run(
        self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError


@pytest.fixture(autouse=True)
def _config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / ".vibey-gh.toml").write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GH_REPO", raising=False)


def forge_run(gh: ScriptedGh, *argv: str, repo: str = "o/r") -> int:
    def automation(cfg: GhConfig | None = None, *, retry: object = None) -> GitHubForge:
        root = InfrastructureGhConfig.find_root()
        return GitHubForge(root=root, transport=gh)

    services = CliServices(forge_selector=StandIn.over(ForgeSelector, automation=automation))
    extra = ["--repo", repo] if repo else []
    return Cli.main(["forge", *argv, *extra], services=services)


def said(value: object) -> tuple[int, str, str]:
    return (0, json.dumps(value), "")


# ---------------------------------------------------------------- reads that print a value


@pytest.mark.parametrize(
    ("argv", "answer", "printed"),
    [
        (["ref", "sha", "main"], said({"object": {"sha": "abc"}}), "abc\n"),
        (["ref", "sha", "main"], NOT_FOUND, ""),
        (["ref", "protected", "main"], said({"protected": True}), "true\n"),
        (["ref", "protected", "main"], said({}), "false\n"),
        (["ref", "protected", "main"], NOT_FOUND, ""),
        (["compare", "status", "a", "b"], said({"status": "ahead"}), "ahead\n"),
        (["compare", "status", "a", "b"], NOT_FOUND, ""),
        (["compare", "diff", "a", "b"], (0, "diff --git\n", ""), "diff --git\n"),
        (["change-request", "diff", "7"], (0, "d\n", ""), "d\n"),
        (["run", "log-failed", "5"], (0, "boom\n", ""), "boom\n"),
        (["commit", "change-request", "s"], said([{"number": 4, "state": "closed"}]), "4\n"),
        (
            ["commit", "change-request", "s", "--open"],
            said([{"number": 4, "state": "closed"}, {"number": 9, "state": "open"}]),
            "9\n",
        ),
        (["commit", "change-request", "s", "--open"], said(["x", {"state": "open"}]), ""),
        (["commit", "change-request", "s"], NOT_FOUND, ""),
        (
            ["run", "view", "5", "--field", "conclusion"],
            said({"conclusion": "success"}),
            "success\n",
        ),
        (["run", "view", "5"], said({"id": 5}), '{"id": 5}\n'),
        (["run", "view", "5"], NOT_FOUND, ""),
        (
            ["run", "list", "--workflow", "w", "--branch", "b", "--commit", "c", "--status", "s"],
            said([{"databaseId": 1}, {"databaseId": 2}]),
            "1\n2\n",
        ),
        (["repository", "view", "--field", "homepage"], said({"homepage": "u"}), "u\n"),
        (["repository", "topics"], said({"names": ["b", "a"]}), "a\nb\n"),
        (["repository", "has", "releases"], said([{}]), "true\n"),
        (["repository", "has", "deployments"], said([]), "false\n"),
        (["repository", "has", "releases"], NOT_FOUND, ""),
        (["repository", "security", "vulnerability-alerts"], OK, "true\n"),
        (["repository", "security", "vulnerability-alerts"], NOT_FOUND, "false\n"),
        (
            ["repository", "security", "automated-security-fixes"],
            said({"enabled": False}),
            "false\n",
        ),
        (["permission", "view", "someone"], said({"permission": "admin"}), "admin\n"),
        (["release", "view", "v1"], OK, "v1\n"),
        (["release", "view", "v1"], (1, "", "release not found"), ""),
    ],
)
def test_a_read_prints_the_answer(
    argv: list[str],
    answer: tuple[int, str, str],
    printed: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert forge_run(ScriptedGh(answer), *argv) == 0
    assert capsys.readouterr().out == printed


def test_run_list_passes_only_the_filters_given() -> None:
    gh = ScriptedGh(said([]))
    assert forge_run(gh, "run", "list", "--workflow", "w", "--limit", "3") == 0
    assert gh.calls[0] == [
        *["run", "list", "--repo", "o/r", "--limit", "3", "--workflow", "w"],
        *["--json", "databaseId"],
    ]


def test_check_runs_are_read_to_the_last_page(capsys: pytest.CaptureFixture[str]) -> None:
    pages = '[{"name": "a"}]\n[{"name": "b"}]'
    gh = ScriptedGh((0, pages, ""))
    assert forge_run(gh, "check-run", "list", "--sha", "s") == 0
    assert [run["name"] for run in json.loads(capsys.readouterr().out)] == ["a", "b"]
    assert "--paginate" in gh.calls[0]


def test_present_paths_leaves_removed_files_out(capsys: pytest.CaptureFixture[str]) -> None:
    listing = said([{"filename": "a", "status": "added"}, {"filename": "b", "status": "removed"}])
    assert forge_run(ScriptedGh(listing), "change-request", "present-paths", "7") == 0
    assert capsys.readouterr().out == "a\n"


@pytest.mark.parametrize(
    ("head", "field", "printed"),
    [
        ({"nameWithOwner": "f/r"}, "headRepository", "f/r\n"),
        ({"name": "r", "nameWithOwner": ""}, "headRepository", "f/r\n"),
        (None, "headRepository", "\n"),
        (None, "baseRefOid", "abc\n"),
    ],
)
def test_view_answers_the_origin_fields(
    head: dict[str, str] | None,
    field: str,
    printed: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    value = {"baseRefOid": "abc", "headRepository": head, "headRepositoryOwner": {"login": "f"}}
    gh = ScriptedGh(said(value))
    assert forge_run(gh, "change-request", "view", "7", "--field", field) == 0
    assert capsys.readouterr().out == printed


# ---------------------------------------------------------------- files


def test_file_show_writes_the_bytes(tmp_path: Path) -> None:
    content = base64.b64encode(b"a\r\nb\x00").decode()
    gh = ScriptedGh(said({"encoding": "base64", "content": content}))
    out = tmp_path / "out"
    assert forge_run(gh, "file", "show", "d/a b.py", "--ref", "s", "--output", str(out)) == 0
    assert out.read_bytes() == b"a\r\nb\x00"
    assert gh.calls[0] == ["api", "repos/o/r/contents/d/a%20b.py?ref=s"]


def test_file_show_reads_a_large_file_from_its_blob(tmp_path: Path) -> None:
    content = base64.b64encode(b"big").decode()
    gh = ScriptedGh(
        said({"encoding": "none", "sha": "f00"}), said({"encoding": "base64", "content": content})
    )
    out = tmp_path / "out"
    assert forge_run(gh, "file", "show", "a", "--ref", "s", "--output", str(out)) == 0
    assert out.read_bytes() == b"big"
    assert gh.calls[1] == ["api", "repos/o/r/git/blobs/f00"]


def test_file_show_tells_an_absent_file_from_an_empty_one(tmp_path: Path) -> None:
    out = tmp_path / "out"
    argv = ["file", "show", "a", "--ref", "s", "--output", str(out)]
    assert forge_run(ScriptedGh(NOT_FOUND), *argv) == 3
    assert not out.exists()


@pytest.mark.parametrize(
    "answers",
    [
        [DOWN],
        [said({"encoding": "none", "sha": "f"}), DOWN],
        [said({"encoding": "none", "sha": "f"}), NOT_FOUND],
        [said({"encoding": "none"})],
        [said({"encoding": "base64", "content": "a"})],
    ],
)
def test_file_show_writes_nothing_it_could_not_read(
    answers: list[tuple[int, str, str]], tmp_path: Path
) -> None:
    out = tmp_path / "out"
    code = forge_run(ScriptedGh(*answers), "file", "show", "a", "--ref", "s", "--output", str(out))
    assert code in (1, 3)
    assert not out.exists()


# ---------------------------------------------------------------- writes


def test_workflow_dispatch_passes_the_ref_and_inputs() -> None:
    gh = ScriptedGh(OK, OK)
    argv = ["workflow", "dispatch", "w.yml", "--ref", "main", "--field", "pr=7"]
    assert forge_run(gh, *argv, "--field", "s=x") == 0
    assert forge_run(gh, "workflow", "dispatch", "w.yml") == 0
    assert gh.calls[0] == [
        *["workflow", "run", "w.yml", "--repo", "o/r", "--ref", "main"],
        *["-f", "pr=7", "-f", "s=x"],
    ]
    assert gh.calls[1] == ["workflow", "run", "w.yml", "--repo", "o/r"]


def test_a_refused_dispatch_is_not_asked_again() -> None:
    gh = ScriptedGh((1, "", "HTTP 504"))
    assert forge_run(gh, "workflow", "dispatch", "w.yml") == 1
    assert len(gh.calls) == 1


def test_check_run_create_posts_a_completed_run() -> None:
    gh = ScriptedGh(OK)
    argv = ["check-run", "create", "--name", "PR evaluate / gate", "--sha", "s"]
    assert forge_run(gh, *argv, "--conclusion", "success", "--title", "t", "--summary", "u") == 0
    assert gh.calls[0][:4] == ["api", "repos/o/r/check-runs", "--method", "POST"]
    assert "status=completed" in gh.calls[0]
    assert "output[title]=t" in gh.calls[0]


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["ref", "delete", "h"], ["api", "repos/o/r/git/refs/heads/h", "--method", "DELETE"]),
        (
            ["run", "download", "5", "--name", "n", "--dir", "d"],
            ["run", "download", "5", "--name", "n", "--dir", "d", "--repo", "o/r"],
        ),
        (
            ["release", "upload", "v1", "a", "b"],
            ["release", "upload", "v1", "a", "b", "--clobber", "--repo", "o/r"],
        ),
        (
            ["repository", "security", "vulnerability-alerts", "--enable"],
            ["api", "repos/o/r/vulnerability-alerts", "--method", "PUT"],
        ),
        (
            ["repository", "security", "automated-security-fixes", "--disable"],
            ["api", "repos/o/r/automated-security-fixes", "--method", "DELETE"],
        ),
        (["auth", "setup-git"], ["auth", "setup-git"]),
    ],
)
def test_a_write_runs_one_command(argv: list[str], expected: list[str]) -> None:
    gh = ScriptedGh(OK)
    assert forge_run(gh, *argv) == 0
    assert gh.calls[-1] == expected


def test_repository_update_and_topics_send_the_file(tmp_path: Path) -> None:
    settings = tmp_path / "s.json"
    settings.write_text('{"has_wiki": false}', encoding="utf-8")
    topics = tmp_path / "t.json"
    topics.write_text('{"names": ["a"]}', encoding="utf-8")
    gh = ScriptedGh(OK, OK)
    assert forge_run(gh, "repository", "update", "--input", str(settings)) == 0
    assert forge_run(gh, "repository", "topics", "--set", str(topics)) == 0
    assert json.loads(gh.inputs[0] or "") == {"has_wiki": False}
    assert gh.calls[1][1] == "repos/o/r/topics"
    assert json.loads(gh.inputs[1] or "") == {"names": ["a"]}


@pytest.mark.parametrize(
    ("argv", "content"),
    [(["update", "--input"], "[]"), (["topics", "--set"], "[]"), (["topics", "--set"], "{}")],
)
def test_a_malformed_input_sends_nothing(argv: list[str], content: str, tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(content, encoding="utf-8")
    gh = ScriptedGh()
    assert forge_run(gh, "repository", *argv, str(bad)) == 1
    assert gh.calls == []


def test_create_can_open_a_draft() -> None:
    gh = ScriptedGh((0, "https://github.com/o/r/pull/12\n", ""))
    argv = ["change-request", "create", "--base", "b", "--head", "h", "--title", "t"]
    assert forge_run(gh, *argv, "--body", "x", "--draft") == 0
    assert "--draft" in gh.calls[0]


# ---------------------------------------------------------------- refusals


@pytest.mark.parametrize(
    "argv",
    [
        ["ref", "sha", "b"],
        ["ref", "protected", "b"],
        ["ref", "delete", "b"],
        ["release", "view", "v"],
        ["release", "upload", "v", "f"],
        ["compare", "status", "a", "b"],
        ["compare", "diff", "a", "b"],
        ["change-request", "diff", "7"],
        ["change-request", "present-paths", "7"],
        ["change-request", "view", "7", "--field", "baseRefOid"],
        ["commit", "change-request", "s"],
        ["check-run", "list", "--sha", "s"],
        ["run", "view", "5"],
        ["run", "list"],
        ["run", "log-failed", "5"],
        ["run", "download", "5", "--name", "n", "--dir", "d"],
        ["repository", "view"],
        ["repository", "topics"],
        ["repository", "has", "releases"],
        ["repository", "security", "vulnerability-alerts"],
        ["repository", "security", "vulnerability-alerts", "--enable"],
        ["permission", "view", "u"],
        ["workflow", "dispatch", "w"],
    ],
)
def test_a_refusal_prints_no_value(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert forge_run(ScriptedGh(*[DOWN] * 6), *argv) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("vibey-gh: forge: ")


@pytest.mark.parametrize(
    ("argv", "answer"),
    [
        (["ref", "sha", "b"], said({})),
        (["ref", "sha", "b"], said([])),
        (["ref", "sha", "b"], (0, "not json", "")),
        (["compare", "status", "a", "b"], said({})),
        (["check-run", "list", "--sha", "s"], (0, "{}", "")),
        (["change-request", "present-paths", "7"], (0, "nope", "")),
        (["change-request", "view", "7", "--field", "baseRefOid"], said({})),
        (["run", "list"], said([{}])),
        (["run", "view", "5", "--field", "nope"], said({})),
        (["repository", "topics"], said({})),
        (["repository", "security", "automated-security-fixes"], (0, "nope", "")),
        (["permission", "view", "u"], said({})),
        (["ref", "sha", "b"], (1, "", "")),
    ],
)
def test_an_unreadable_answer_is_refused(argv: list[str], answer: tuple[int, str, str]) -> None:
    assert forge_run(ScriptedGh(answer), *argv) == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["ref", "sha", "b"],
        ["auth", "setup-git"],
        ["run", "list"],
        ["repository", "security", "vulnerability-alerts"],
    ],
)
def test_a_missing_client_is_reported(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert forge_run(Missing(), *argv) == 1
    assert "not installed" in capsys.readouterr().err


def test_a_repository_that_cannot_be_named_is_reported(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert forge_run(ScriptedGh(DOWN), "ref", "sha", "b", repo="") == 1
    assert "403" in capsys.readouterr().err


def test_the_repository_is_asked_for_when_none_is_named() -> None:
    gh = ScriptedGh(said({"nameWithOwner": "o/r"}), said({"object": {"sha": "s"}}))
    assert forge_run(gh, "ref", "sha", "b", repo="") == 0
    assert gh.calls[1] == ["api", "repos/o/r/git/ref/heads/b"]


def test_another_forge_refuses_the_github_only_verbs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".vibey-gh.toml").write_text(
        '[platform]\nkind = "forgejo"\nrepository = "o/r"\n', encoding="utf-8"
    )
    services = CliServices(forge_selector=ForgeSelector)
    assert Cli.main(["forge", "run", "list"], services=services) == 1
    assert "forgejo does not support" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("forge_class", "route", "answer", "key", "expected"),
    [
        (GitLabForge, "projects/o%2Fr/merge_requests POST", {"iid": 4}, "title", "Draft: T"),
        (ForgejoForge, "repos/o/r/pulls POST", {"number": 4}, "title", "WIP: T"),
        (BitbucketForge, "repositories/o/r/pullrequests POST", {"id": 4}, "draft", True),
    ],
)
def test_every_adapter_can_open_a_draft(
    forge_class: type[GitLabForge | ForgejoForge | BitbucketForge],
    route: str,
    answer: dict[str, int],
    key: str,
    expected: object,
    tmp_path: Path,
) -> None:
    transport = RoutedTransport({route: (answer, "")})
    forge = forge_class(root=tmp_path, repository="o/r", transport=transport)
    opened = forge.create_change_request(base="b", head="h", title="T", body="B", draft=True)
    assert opened == (4, "")
    assert json.loads(transport.calls[-1][-1])[key] == expected
