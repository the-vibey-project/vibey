# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forecast and forge-snapshot reach the forge through the adapter (#1577)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tests.infrastructure.gh.test_forge_adapters import ScriptedTransport
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.delivery_source_reader import DeliverySourceReader
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

ROOT = Path("/repo")


def _forgejo(*responses: tuple[object, str]) -> tuple[ForgejoForge, ScriptedTransport]:
    transport = ScriptedTransport(*responses)
    return ForgejoForge(root=ROOT, repository="o/r", transport=transport), transport


def _gitlab(*responses: tuple[object, str]) -> tuple[GitLabForge, ScriptedTransport]:
    transport = ScriptedTransport(*responses)
    return GitLabForge(root=ROOT, repository="o/r", transport=transport), transport


def test_github_asks_gh_the_same_two_questions_as_before() -> None:
    transport = ScriptedTransport(
        ([{"number": 1, "state": "OPEN", "labels": [{"name": "size/M"}]}, "x"], ""),
        ([{"number": 2, "state": "MERGED", "mergedAt": "2026-09-18T00:00:00Z", "labels": []}], ""),
    )
    forge = GitHubForge(root=ROOT, repository="o/r", transport=transport)
    issues, issue_problem = forge.delivery_issues(limit=25)
    pulls, pull_problem = forge.delivery_change_requests(limit=25)
    assert (issue_problem, pull_problem) == ("", "")
    assert issues[0].labels == ("size/M",) and pulls[0].merged_at == "2026-09-18T00:00:00Z"
    common = ("--repo", "o/r", "--state", "all", "--limit", "25", "--json")
    assert transport.calls == [
        ("issue", "list", *common, "number,state,labels"),
        ("pr", "list", *common, "number,state,mergedAt,labels"),
    ]


@pytest.mark.parametrize("verb", ["delivery_issues", "delivery_change_requests"])
def test_github_reports_what_it_could_not_read(verb: str) -> None:
    def github(*responses: tuple[object, str], repository: str = "o/r") -> GitHubForge:
        return GitHubForge(
            root=ROOT, repository=repository, transport=ScriptedTransport(*responses)
        )

    assert getattr(github(([], "down")), verb)(limit=1) == ((), "down")
    assert getattr(github(({}, "")), verb)(limit=1)[1].endswith("with something other than a list")


def test_github_without_a_repository_name_reads_nothing(fake_gh, tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("GH_REPO", raising=False)
    fake_gh.script({"repo view --json nameWithOwner": {"code": 1, "err": "no remote"}})
    forge = GitHubForge(root=tmp_path)
    for verb in ("delivery_issues", "delivery_change_requests"):
        rows, problem = getattr(forge, verb)(limit=1)
        assert rows == () and problem
    assert not [call for call in fake_gh.calls() if " list " in f" {call} "]


def test_forgejo_rows_become_the_neutral_observations() -> None:
    forge, transport = _forgejo(
        ([{"number": 1, "state": "open", "labels": [{"name": "size/L"}]}, {"number": "x"}], ""),
        ([], ""),
        (
            [
                {"number": 2, "state": "closed", "merged_at": "2026-09-18T00:00:00Z"},
                {"number": 3, "state": "open", "merged_at": None},
                {"number": None},
            ],
            "",
        ),
    )
    issues, _ = forge.delivery_issues(limit=50)
    pulls, _ = forge.delivery_change_requests(limit=50)
    assert [(i.number, i.state, i.labels) for i in issues] == [(1, "OPEN", ("size/L",))]
    assert [(p.number, p.state) for p in pulls] == [(2, "MERGED"), (3, "OPEN")]
    assert "repos/o/r/issues?state=all&type=issues" in transport.calls[0][0]
    assert any("repos/o/r/pulls?state=all" in call[0] for call in transport.calls)


def test_gitlab_rows_become_the_neutral_observations() -> None:
    forge, transport = _gitlab(
        ([{"iid": 1, "state": "opened", "labels": ["size/S"]}, {"iid": None}], ""),
        (
            [
                {"iid": 2, "state": "merged", "merged_at": "2026-09-18T00:00:00Z", "labels": "bad"},
                {"iid": 3, "state": "locked", "merged_at": None, "labels": []},
                {"iid": "x"},
            ],
            "",
        ),
    )
    issues, _ = forge.delivery_issues(limit=50)
    pulls, _ = forge.delivery_change_requests(limit=50)
    assert [(i.number, i.state, i.labels) for i in issues] == [(1, "OPEN", ("size/S",))]
    assert [(p.number, p.state, p.labels) for p in pulls] == [(2, "MERGED", ()), (3, "CLOSED", ())]
    assert "projects/o%2Fr/issues?scope=all" in transport.calls[0][0]
    assert "projects/o%2Fr/merge_requests?scope=all&state=all" in transport.calls[1][0]


@pytest.mark.parametrize("build", [_forgejo, _gitlab])
@pytest.mark.parametrize("verb", ["delivery_issues", "delivery_change_requests"])
def test_a_listing_that_failed_is_never_an_empty_one(build, verb: str) -> None:
    forge, _ = build(([], "down"))
    assert getattr(forge, verb)(limit=5) == ((), "down")


@pytest.mark.parametrize("verb", ["delivery_issues", "delivery_change_requests"])
def test_bitbucket_refuses_rather_than_counting_nothing(verb: str) -> None:
    forge = BitbucketForge(root=ROOT, repository="o/r", transport=ScriptedTransport())
    rows, problem = getattr(forge, verb)(limit=5)
    assert rows == () and "bitbucket" in problem.lower()


def _git(args, cwd):
    del cwd
    return subprocess.CompletedProcess(args, 0, "" if args[0] == "log" else "abc\n", "")


def test_the_reader_asks_the_adapter_about_the_named_repository() -> None:
    forge, transport = _forgejo(([], ""), ([], "down"))
    snapshot = DeliverySourceReader(forge=forge, git_run=_git).read("a/b", root=ROOT, limit=5)
    assert all("repos/a/b/" in call[0] for call in transport.calls)
    assert snapshot.problems == ("pull requests: down",)


def test_forecast_on_a_forgejo_platform_never_runs_gh(
    fake_gh, tmp_path, monkeypatch, capsys
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".vibey-gh.toml").write_text(
        '[platform]\nkind = "forgejo"\nhost = "forge.invalid"\nrepository = "o/r"\n',
        encoding="utf-8",
    )
    code = Cli.main(["forecast", "--no-record", "--json"])
    printed = capsys.readouterr()
    assert code == 0, printed.err
    problems = " ".join(json.loads(printed.out)["problems"])
    assert "Forgejo transport failure" in problems and fake_gh.calls() == []


def test_forecast_says_when_no_repository_can_be_named(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".vibey-gh.toml").write_text('[platform]\nkind = "forgejo"\n', encoding="utf-8")
    assert Cli.main(["forecast", "--no-record"]) == 1
    assert "no Forgejo repository is named" in capsys.readouterr().err


def test_the_selector_builds_the_snapshot_reader_for_the_forge_asked_for(tmp_path) -> None:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.platform_config import PlatformConfig

    cfg = GhConfig(root=tmp_path, platform=PlatformConfig(kind="forgejo", host="forge.invalid"))
    for forge in ("github", "forgejo"):
        reader = ForgeSelector().snapshot_reader(cfg, forge=forge, repository="o/r", per_page=10)
        assert (reader.forge, reader.repository) == (forge, "o/r")


def test_a_bare_github_snapshot_asks_gh_which_repository(fake_gh, tmp_path, monkeypatch) -> None:
    from vibey.infrastructure.gh.models.gh_config import GhConfig

    monkeypatch.delenv("GH_REPO", raising=False)
    fake_gh.script({"repo view --json nameWithOwner": {"out": '{"nameWithOwner": "a/b"}'}})
    assert ForgeSelector().repository_for(GhConfig(root=tmp_path), "github") == ("a/b", "")
    assert ForgeSelector().repository_for(GhConfig(root=tmp_path), "forgejo") == ("", "")
