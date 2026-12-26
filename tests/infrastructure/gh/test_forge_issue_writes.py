# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The adapter verbs that write issues for automation (#1577): the tracking issue's and the
triage sweep's, on each forge, and the selection that keeps a GitHub adopter on GitHub."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_retry import GhRetry
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_hub_pipelines import GitHubPipelines
from vibey.infrastructure.gh.services.git_hub_reads import GitHubReads
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.release_history import ReleaseHistory
from vibey.infrastructure.gh.services.review_outcome_reader import ReviewOutcomeReader
from vibey.infrastructure.gh.services.tracking_issue import TrackingIssue


class Gh:
    """A `gh` that answers each call from a queue of `(returncode, stdout, stderr)`."""

    executable = "gh"

    def __init__(self, *answers: tuple[int, str, str]) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, ...]] = []
        self.stdin: list[str | None] = []

    def run(
        self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(args))
        self.stdin.append(stdin)
        code, out, err = self.answers.pop(0)
        return subprocess.CompletedProcess(list(args), code, out, err)

    def json(self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None) -> Any:
        run = self.run(args, cwd=cwd, stdin=stdin)
        if run.returncode:
            raise RuntimeError(f"gh {' '.join(args)}: {run.stderr.strip()}")
        return json.loads(run.stdout or "null")


class Http:
    """A REST transport that answers by `"<METHOD> <path>"` and records what it was sent."""

    executable = "http"

    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes = routes
        self.sent: list[tuple[str, str, Any]] = []

    def survey(
        self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None
    ) -> tuple[Any, str]:
        path = args[0]
        method = args[1] if len(args) > 1 else "GET"
        body = json.loads(args[2]) if len(args) > 2 and args[2] else None
        self.sent.append((method, path, body))
        route = f"{method} {path}"
        if route not in self.routes:
            return [], f"no route for {route}"
        return self.routes[route], ""


def github(*answers: tuple[int, str, str]) -> tuple[GitHubForge, Gh]:
    gh = Gh(*answers)
    return GitHubForge(root=".", repository="o/r", transport=gh), gh


ISSUES = "repos/o/r/issues?state=open&per_page=100"


def test_github_lists_every_open_issue_body_and_leaves_pull_requests_out():
    listing = json.dumps([{"number": 3, "body": "a"}, {"number": 4, "pull_request": {}}])
    second = json.dumps([{"number": 5, "body": None}])
    forge, gh = github((0, listing + second, ""))
    assert forge.open_issue_bodies() == (
        ({"number": 3, "body": "a"}, {"number": 5, "body": ""}),
        "",
    )
    assert gh.calls == [("api", "--paginate", ISSUES)]


def test_github_says_why_a_listing_could_not_be_read():
    forge, _ = github((1, "", "HTTP 502"))
    assert forge.open_issue_bodies() == ((), f"gh api {ISSUES}: HTTP 502")
    forge, _ = github((0, "{}", ""))
    bodies, problem = forge.open_issue_bodies()
    assert bodies == () and "could not be read" in problem
    forge, _ = github((0, "[", ""))
    assert forge.issue_comment_bodies(7)[0] == ()


def test_github_reads_comment_bodies():
    forge, gh = github((0, json.dumps([{"body": "one"}, {"body": None}]), ""))
    assert forge.issue_comment_bodies(7) == (("one", ""), "")
    assert gh.calls == [("api", "--paginate", "repos/o/r/issues/7/comments?per_page=100")]


def test_github_creates_updates_and_closes_an_issue_through_stdin():
    forge, gh = github((0, '{"number": 9}', ""), (0, "{}", ""), (0, "{}", ""))
    assert forge.create_issue("t", "b", ["red"]) == (9, "")
    assert forge.update_issue(9, "t2", "b2") == (True, "")
    assert forge.close_issue(9) == (True, "")
    assert gh.calls == [
        ("api", "repos/o/r/issues", "--method", "POST", "--input", "-"),
        ("api", "repos/o/r/issues/9", "--method", "PATCH", "--input", "-"),
        ("api", "repos/o/r/issues/9", "--method", "PATCH", "--input", "-"),
    ]
    assert [json.loads(s or "") for s in gh.stdin] == [
        {"title": "t", "body": "b", "labels": ["red"]},
        {"title": "t2", "body": "b2"},
        {"state": "closed", "state_reason": "completed"},
    ]


def test_github_reports_a_refused_issue_write():
    forge, gh = github((1, "", "HTTP 403"), (1, "", "HTTP 403"), (0, "{}", ""))
    number, problem = forge.create_issue("t", "b", [])
    assert number is None and "HTTP 403" in problem
    assert forge.close_issue(9)[0] is False
    assert json.loads(gh.stdin[0] or "") == {"title": "t", "body": "b"}
    number, problem = forge.create_issue("t", "b", [])
    assert number is None and "did not name" in problem


def test_github_issue_summaries_and_label_edits_are_the_triage_calls():
    listing = json.dumps([{"number": 1, "title": "x"}])
    forge, gh = github((0, listing, ""), (0, "", ""), (1, "", "no such label"))
    assert forge.open_issue_summaries(limit=5) == (({"number": 1, "title": "x"},), "")
    assert forge.edit_issue_labels(1, add=["a"], remove=["b", "c"]) == (True, "")
    assert forge.edit_issue_labels(1, add=["a"], remove=[])[0] is False
    assert gh.calls[:2] == [
        (
            "issue",
            "list",
            "--repo",
            "o/r",
            "--state",
            "open",
            "--limit",
            "5",
            "--json",
            "number,title,body,labels,createdAt",
        ),
        (
            "issue",
            "edit",
            "1",
            "--repo",
            "o/r",
            "--remove-label",
            "b",
            "--remove-label",
            "c",
            "--add-label",
            "a",
        ),
    ]


def test_github_issue_summaries_say_why_they_could_not_be_read():
    forge, _ = github((1, "", "boom"), (0, "{}", ""), (0, "", ""))
    assert "boom" in forge.open_issue_summaries(limit=1)[1]
    assert "not a list" in forge.open_issue_summaries(limit=1)[1]
    assert forge.open_issue_summaries(limit=1) == ((), "")


def forgejo(routes: dict[str, Any]) -> tuple[ForgejoForge, Http]:
    http = Http(routes)
    return ForgejoForge(root=".", repository="o/r", transport=http), http


def test_forgejo_writes_issues():
    page = "repos/o/r/issues?state=open&type=issues"
    http_routes = {
        f"GET {page}&page=1&limit=50": [
            {"number": 2, "title": "T", "body": "b", "labels": [{"name": "l"}], "created_at": "d"}
        ],
        f"GET {page}&page=2&limit=50": [],
        "GET repos/o/r/issues/2/comments": [{"body": "c"}],
        "GET repos/o/r/labels?page=1&limit=50": [{"id": 4, "name": "red"}],
        "GET repos/o/r/labels?page=2&limit=50": [],
        "POST repos/o/r/issues": {"number": 8},
        "PATCH repos/o/r/issues/8": {},
        "POST repos/o/r/issues/8/labels": {},
        "DELETE repos/o/r/issues/8/labels/4": {},
    }
    forge, http = forgejo(http_routes)
    assert forge.open_issue_bodies() == (({"number": 2, "body": "b"},), "")
    assert forge.open_issue_summaries(limit=1) == (
        ({"number": 2, "title": "T", "body": "b", "labels": [{"name": "l"}], "createdAt": "d"},),
        "",
    )
    assert forge.issue_comment_bodies(2) == (("c",), "")
    assert forge.create_issue("t", "b", ["red"]) == (8, "")
    assert http.sent[-1] == ("POST", "repos/o/r/issues", {"title": "t", "body": "b", "labels": [4]})
    assert forge.update_issue(8, "t2", "b2") == (True, "")
    assert forge.close_issue(8) == (True, "")
    assert http.sent[-1] == ("PATCH", "repos/o/r/issues/8", {"state": "closed"})
    assert forge.edit_issue_labels(8, add=["red"], remove=["red"]) == (True, "")


def test_forgejo_reports_what_it_could_not_do():
    forge, _ = forgejo({})
    assert forge.open_issue_bodies()[1]
    assert forge.open_issue_summaries(limit=1)[1]
    assert forge.issue_comment_bodies(1)[1]
    assert forge.create_issue("t", "b", ["red"])[0] is None
    assert forge.create_issue("t", "b", [])[0] is None
    assert forge.edit_issue_labels(1, add=[], remove=["red"])[0] is False
    assert forge.edit_issue_labels(1, add=["red"], remove=[])[0] is False
    forge, _ = forgejo(
        {
            "GET repos/o/r/labels?page=1&limit=50": [],
            "POST repos/o/r/issues": {},
        }
    )
    number, problem = forge.create_issue("t", "b", ["missing"])
    assert number is None and "no label" in problem
    number, problem = forge.create_issue("t", "b", [])
    assert number is None and "did not name" in problem


def gitlab(routes: dict[str, Any]) -> tuple[GitLabForge, Http]:
    http = Http(routes)
    return GitLabForge(root=".", repository="o/r", transport=http), http


def test_gitlab_writes_issues():
    base = "projects/o%2Fr/issues"
    forge, http = gitlab(
        {
            f"GET {base}?state=opened&page=1&per_page=100": [
                {"iid": 2, "title": "T", "description": "b", "labels": ["l"], "created_at": "d"}
            ],
            f"GET {base}/2/notes?sort=asc&page=1&per_page=100": [
                {"body": "c"},
                {"body": "moved", "system": True},
            ],
            f"POST {base}": {"iid": 8},
            f"PUT {base}/8": {},
        }
    )
    assert forge.open_issue_bodies() == (({"number": 2, "body": "b"},), "")
    assert forge.open_issue_summaries(limit=1) == (
        ({"number": 2, "title": "T", "body": "b", "labels": [{"name": "l"}], "createdAt": "d"},),
        "",
    )
    assert forge.issue_comment_bodies(2) == (("c",), "")
    assert forge.create_issue("t", "b", ["red", "new"]) == (8, "")
    assert http.sent[-1] == ("POST", base, {"title": "t", "description": "b", "labels": "red,new"})
    assert forge.update_issue(8, "t2", "b2") == (True, "")
    assert forge.close_issue(8) == (True, "")
    assert http.sent[-1] == ("PUT", f"{base}/8", {"state_event": "close"})
    assert forge.edit_issue_labels(8, add=["a", "b"], remove=["c"]) == (True, "")
    assert http.sent[-1] == ("PUT", f"{base}/8", {"add_labels": "a,b", "remove_labels": "c"})


def test_gitlab_reports_what_it_could_not_do():
    forge, _ = gitlab({})
    assert forge.open_issue_bodies()[1]
    assert forge.open_issue_summaries(limit=1)[1]
    assert forge.issue_comment_bodies(1)[1]
    assert forge.create_issue("t", "b", [])[0] is None
    forge, _ = gitlab({"POST projects/o%2Fr/issues": {}})
    assert "did not name" in forge.create_issue("t", "b", [])[1]


def test_bitbucket_refuses_issue_writes_and_never_reports_none_found():
    forge = BitbucketForge(root=".", repository="o/r")
    for value, problem in (
        forge.open_issue_bodies(),
        forge.open_issue_summaries(limit=1),
        forge.issue_comment_bodies(1),
        forge.create_issue("t", "b", []),
        forge.update_issue(1, "t", "b"),
        forge.close_issue(1),
        forge.edit_issue_labels(1, add=["a"], remove=[]),
    ):
        assert not value
        assert problem.startswith("bitbucket does not support ")


def configured(tmp_path: Path, table: str):
    (tmp_path / ".vibey-gh.toml").write_text(table, encoding="utf-8")
    return InfrastructureGhConfig.load_config(tmp_path)


def test_automation_stays_on_github_until_a_forge_is_declared(tmp_path):
    selector = ForgeSelector()
    assert isinstance(selector.automation(configured(tmp_path, "")), GitHubForge)
    declared = configured(tmp_path, '[platform]\nkind = "forgejo"\nrepository = "o/r"\n')
    assert isinstance(selector.automation(declared), ForgejoForge)
    named = configured(tmp_path, '[platform]\nkind = "gitlab"\nrepository = "o/r"\n')
    assert isinstance(selector.automation(named), GitLabForge)


def test_automation_hands_the_retry_to_the_github_transport(tmp_path):
    cfg = configured(tmp_path, "")
    retry = GhRetry(cfg.forge_retry)
    adapter = ForgeSelector().automation(cfg, retry=retry)
    assert isinstance(adapter, GitHubForge)
    assert adapter.transport.retry is retry


# --- what could not be asked is said, never taken as an answer ---------------------------


class Surveyed(Gh):
    """The same `gh`, also answering the read that reports instead of raising."""

    def survey(
        self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None
    ) -> tuple[Any, str]:
        try:
            return self.json(args, cwd=cwd, stdin=stdin), ""
        except RuntimeError as error:
            return [], str(error)


class Unrunnable(Gh):
    """A `gh` that cannot be started at all."""

    def run(
        self, args: Sequence[str], *, cwd: Any = None, stdin: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError("gh")


def test_an_unnamed_repository_is_reported_by_every_issue_read(monkeypatch) -> None:
    monkeypatch.delenv("GH_REPO", raising=False)
    refused = (1, "", "HTTP 404")
    forge = GitHubForge(root=".", transport=Gh(refused, refused, refused))
    for answer in (
        forge.open_issue_bodies(),
        forge.issue_comment_bodies(3),
        forge.create_issue("t", "b", ()),
    ):
        assert not answer[0] and "HTTP 404" in answer[1]


def test_a_listing_gh_cannot_be_started_for_is_reported() -> None:
    forge = GitHubForge(root=".", repository="o/r", transport=Unrunnable())
    rows, problem = forge.open_issue_bodies()
    assert rows == () and "not installed" in problem


def test_jobs_that_cannot_be_listed_are_reported() -> None:
    pipelines = GitHubPipelines(Gh((1, "", "HTTP 502\n")), "o/r")
    jobs, problem = pipelines.run_jobs(7)
    assert jobs == [] and problem.endswith("jobs?per_page=100: HTTP 502")


def test_gitlab_sends_only_the_label_changes_asked_for() -> None:
    http = Http({"PUT projects/o%2Fr/issues/4": ({}, "")})
    forge = GitLabForge(root=".", repository="o/r", transport=http)
    forge.edit_issue_labels(4, add=["a"], remove=[])
    forge.edit_issue_labels(4, add=[], remove=["b"])
    assert [sent[2] for sent in http.sent] == [{"add_labels": "a"}, {"remove_labels": "b"}]


def test_workflow_runs_are_refused_for_a_declared_forge_without_them(tmp_path: Path) -> None:
    cfg = configured(tmp_path, '[platform]\nkind = "forgejo"\nrepository = "o/r"\n')
    with pytest.raises(ValueError, match="GitHub Actions only"):
        ForgeSelector().pipelines(cfg)


def test_workflow_runs_of_an_unnamed_repository_are_an_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GH_REPO", "o/r")
    cfg = configured(tmp_path, "")
    assert ForgeSelector().pipelines(cfg).repository == "o/r"
    monkeypatch.delenv("GH_REPO")
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(RuntimeError):
        ForgeSelector().pipelines(cfg)


def test_an_unread_run_listing_and_an_unopened_issue_raise() -> None:
    reader = ReviewOutcomeReader(
        "o/r", pipelines=GitHubPipelines(Surveyed((1, "", "HTTP 401")), "o/r")
    )
    with pytest.raises(RuntimeError, match="HTTP 401"):
        reader.list_runs(1)
    gh = Gh((0, "[]", ""), (1, "", "HTTP 403"))
    tracker = TrackingIssue(forge=GitHubForge(root=".", repository="o/r", transport=gh))
    with pytest.raises(RuntimeError, match="HTTP 403"):
        tracker.raise_issue("k", "t", "b")


def test_a_job_listing_that_is_not_a_list_is_reported() -> None:
    jobs, problem = GitHubPipelines(Gh((0, '{"jobs": []}', "")), "o/r").run_jobs(7)
    assert jobs == [] and "JSON array" in problem


def test_github_reads_name_the_repository_or_say_why_not(monkeypatch) -> None:
    monkeypatch.setenv("GH_REPO", "o/r")
    assert GitHubReads(Gh()).own_repository() == "o/r"
    monkeypatch.delenv("GH_REPO")
    with pytest.raises(RuntimeError, match="HTTP 401"):
        GitHubReads(Gh((1, "", "HTTP 401"))).own_repository()


def test_a_release_history_on_another_forge_is_unread_not_a_crash(
    tmp_path: Path, monkeypatch
) -> None:
    configured(tmp_path, '[platform]\nkind = "forgejo"\nrepository = "o/r"\n')
    monkeypatch.chdir(tmp_path)
    history = ReleaseHistory("o/r", "99")
    position = history.previous_position("main", "a" * 40)
    assert position.sha is None and "GitHub Actions only" in position.reason
    assert "GitHub Actions only" in history.compare("a" * 40, "b" * 40)[1]
    assert "GitHub Actions only" in history.commit("a" * 40)[1]
