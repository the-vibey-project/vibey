# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The change-request reads: facts, facts with the conversation, and check results."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.services.forgejo_facts import ForgejoFacts
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_facts import GitLabFacts
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

PULL = {
    "number": 7,
    "title": "Add a thing",
    "body": "Body",
    "state": "open",
    "mergeable": True,
    "user": {"login": "ada"},
    "head": {
        "ref": "topic",
        "sha": "abc",
        "repo_id": 1,
        "repo": {"name": "r", "owner": {"login": "o"}},
    },
    "base": {"ref": "develop", "repo_id": 1},
    "changed_files": 1,
}
STATUSES = [{"context": "CI (pull_request)", "status": "success"}]
REVIEWS = [{"user": {"login": "bo"}, "state": "APPROVED"}]
COMMENTS = [{"id": 1, "body": "hi", "user": {"login": "bo"}}]
MR = {
    "iid": 7,
    "title": "Add a thing",
    "description": "Body",
    "state": "opened",
    "has_conflicts": False,
    "author": {"username": "ada"},
    "sha": "abc",
    "source_branch": "topic",
    "target_branch": "develop",
    "source_project_id": 2,
    "target_project_id": 1,
}
GITLAB_STATUSES = [{"name": "CI", "status": "success"}]
APPROVALS = {"approved": True}
NOTES = [{"id": 1, "body": "hi", "author": {"username": "bo"}, "system": False}]
SOURCE = {"path": "fork-r", "namespace": {"full_path": "fork-o"}}
GITLAB_STATUSES_ROUTE = "projects/o%2Fr/repository/commits/abc/statuses?page=1&per_page=100"
GITLAB_NOTES_ROUTE = "projects/o%2Fr/merge_requests/7/notes?sort=asc&page=1&per_page=100"


def _forgejo_routes() -> dict[str, tuple[object, str]]:
    return {
        "repos/o/r/pulls/7": (PULL, ""),
        "repos/o/r/commits/abc/statuses?page=1&limit=50": (STATUSES, ""),
        "repos/o/r/commits/abc/statuses?page=2&limit=50": ([], ""),
        "repos/o/r/pulls/7/reviews?page=1&limit=50": (REVIEWS, ""),
        "repos/o/r/pulls/7/reviews?page=2&limit=50": ([], ""),
        "repos/o/r/issues/7/comments": (COMMENTS, ""),
    }


def _gitlab_routes() -> dict[str, tuple[object, str]]:
    return {
        "projects/o%2Fr/merge_requests/7": (MR, ""),
        GITLAB_STATUSES_ROUTE: (GITLAB_STATUSES, ""),
        "projects/o%2Fr/merge_requests/7/approvals": (APPROVALS, ""),
        GITLAB_NOTES_ROUTE: (NOTES, ""),
        "projects/2": (SOURCE, ""),
    }


def test_the_field_lists_are_todays_byte_for_byte():
    expected_facts = (
        "number",
        "title",
        "state",
        "isDraft",
        "mergeable",
        "mergeStateStatus",
        "reviewDecision",
        "statusCheckRollup",
        "author",
        "labels",
        "headRefOid",
        "headRefName",
        "baseRefName",
        "isCrossRepository",
        "body",
        "changedFiles",
    )
    expected_thread = (
        "number",
        "title",
        "state",
        "isDraft",
        "mergeable",
        "mergeStateStatus",
        "reviewDecision",
        "statusCheckRollup",
        "author",
        "labels",
        "comments",
        "headRefOid",
        "headRefName",
        "headRepository",
        "headRepositoryOwner",
        "isCrossRepository",
        "baseRefName",
        "body",
    )
    assert ",".join(expected_facts) == GitHubForge.CHANGE_REQUEST_FACT_FIELDS
    assert ",".join(expected_thread) == GitHubForge.THREADED_CHANGE_REQUEST_FIELDS


def test_github_facts_ask_the_merge_trains_fields(fake_gh, tmp_path):
    fields = GitHubForge.CHANGE_REQUEST_FACT_FIELDS
    fake_gh.script(
        {
            f"pr view 7 --json {fields}": {"out": '{"number": 7, "title": "T"}'},
            f"pr view 8 --json {fields}": {"out": "[]"},
            f"pr view 9 --json {fields}": {"err": "no pull request 9\n", "code": 1},
            f"pr view 10 --json {fields}": {"out": ""},
            f"pr view 7 --repo o/r --json {fields}": {"out": '{"number": 7}'},
        }
    )
    forge = GitHubForge(root=tmp_path)
    assert forge.change_request_facts(7) == ({"number": 7, "title": "T"}, "")
    argv = ["pr", "view", "7", "--json", fields]
    expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected
    not_object = "`gh pr view` returned JSON that is not an object"
    assert forge.change_request_facts(8) == (None, not_object)
    assert forge.change_request_facts(10) == (None, not_object)
    refused = f"gh pr view 9 --json {fields}: no pull request 9"
    assert forge.change_request_facts(9) == (None, refused)
    assert forge.for_repository("o/r").change_request_facts(7) == ({"number": 7}, "")
    bound = ["pr", "view", "7", "--repo", "o/r", "--json", fields]
    assert fake_gh.invocations()[-1]["argv"] == bound


def test_github_thread_asks_pr_automations_fields(fake_gh, tmp_path):
    fields = GitHubForge.THREADED_CHANGE_REQUEST_FIELDS
    fake_gh.script(
        {
            f"pr view 7 --json {fields}": {"out": '{"number": 7, "comments": []}'},
            f"pr view 8 --json {fields}": {"out": "null"},
            f"pr view 7 --repo o/r --json {fields}": {"out": '{"number": 7}'},
        }
    )
    forge = GitHubForge(root=tmp_path)
    assert forge.change_request_with_thread(7) == ({"number": 7, "comments": []}, "")
    argv = ["pr", "view", "7", "--json", fields]
    expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected
    not_object = "`gh pr view` returned JSON that is not an object"
    assert forge.change_request_with_thread(8) == (None, not_object)
    assert forge.for_repository("o/r").change_request_with_thread(7) == ({"number": 7}, "")
    bound = ["pr", "view", "7", "--repo", "o/r", "--json", fields]
    assert fake_gh.invocations()[-1]["argv"] == bound


def test_github_check_results_count_only_finished_checks(fake_gh, tmp_path, monkeypatch):
    monkeypatch.setenv("GH_REPO", "o/r")
    runs = {
        "check_runs": [
            {"name": "CI", "status": "completed", "conclusion": "success"},
            {"name": "Lint", "status": "in_progress", "conclusion": None},
            {"name": "Docs", "status": "completed", "conclusion": None},
            "not-a-run",
        ]
    }
    key = "api repos/o/r/commits/abc/check-runs?per_page=100&page=1"
    fake_gh.script({key: {"out": json.dumps(runs)}})
    forge = GitHubForge(root=tmp_path)
    expected = (
        CheckResult("CI", "abc", "success"),
        CheckResult("Lint", "abc", ""),
        CheckResult("Docs", "abc", ""),
    )
    assert forge.get_check_results("abc") == (expected, "")
    argv = ["api", "repos/o/r/commits/abc/check-runs?per_page=100&page=1"]
    invoked = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == invoked
    fake_gh.script({key: {"out": "[]"}})
    assert forge.get_check_results("abc") == ((), "Expected object for check-runs")
    fake_gh.script({key: {"out": '{"check_runs": {}}'}})
    assert forge.get_check_results("abc") == ((), "check_runs field is not a list")


def test_forgejo_reads_route_to_pulls_statuses_reviews_and_comments(tmp_path):
    transport = RoutedTransport(_forgejo_routes())
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    facts = ForgejoFacts()
    assert forge.change_request_facts(7) == (facts.change_request(PULL, STATUSES, REVIEWS), "")
    threaded = facts.threaded(PULL, STATUSES, REVIEWS, COMMENTS)
    assert forge.change_request_with_thread(7) == (threaded, "")
    check = facts.check_result(STATUSES[0], "abc")
    assert forge.get_check_results("abc") == ((check,), "")
    expected = [
        ("repos/o/r/pulls/7",),
        ("repos/o/r/commits/abc/statuses?page=1&limit=50",),
        ("repos/o/r/commits/abc/statuses?page=2&limit=50",),
        ("repos/o/r/pulls/7/reviews?page=1&limit=50",),
        ("repos/o/r/pulls/7/reviews?page=2&limit=50",),
    ]
    assert transport.calls[:5] == expected


@pytest.mark.parametrize(
    "missing",
    [
        "repos/o/r/pulls/7",
        "repos/o/r/commits/abc/statuses?page=1&limit=50",
        "repos/o/r/pulls/7/reviews?page=1&limit=50",
        "repos/o/r/issues/7/comments",
    ],
)
def test_forgejo_reads_stop_at_the_first_problem(tmp_path, missing):
    routes = {key: value for key, value in _forgejo_routes().items() if key != missing}
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    expected = (None, f"no route for {missing}")
    assert forge.change_request_with_thread(7) == expected
    if missing != "repos/o/r/issues/7/comments":
        assert forge.change_request_facts(7) == expected


def test_gitlab_reads_use_the_repository_commits_statuses_route(tmp_path):
    transport = RoutedTransport(_gitlab_routes())
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    facts = GitLabFacts()
    plain = facts.change_request(MR, GITLAB_STATUSES, APPROVALS)
    assert forge.change_request_facts(7) == (plain, "")
    threaded = facts.threaded(MR, GITLAB_STATUSES, APPROVALS, NOTES, SOURCE)
    assert forge.change_request_with_thread(7) == (threaded, "")
    check = facts.check_result(GITLAB_STATUSES[0], "abc")
    assert forge.get_check_results("abc") == ((check,), "")
    assert (GITLAB_STATUSES_ROUTE,) in transport.calls
    assert all("projects/o%2Fr/commits/" not in call[0] for call in transport.calls)
    same = {**MR, "source_project_id": 1}
    routes = {**_gitlab_routes(), "projects/o%2Fr/merge_requests/7": (same, "")}
    transport = RoutedTransport(routes)
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    expected = (facts.threaded(same, GITLAB_STATUSES, APPROVALS, NOTES, {}), "")
    assert forge.change_request_with_thread(7) == expected
    assert all(call[0] != "projects/2" for call in transport.calls)


@pytest.mark.parametrize(
    "missing",
    [
        "projects/o%2Fr/merge_requests/7",
        GITLAB_STATUSES_ROUTE,
        "projects/o%2Fr/merge_requests/7/approvals",
        GITLAB_NOTES_ROUTE,
        "projects/2",
    ],
)
def test_gitlab_reads_stop_at_the_first_problem(tmp_path, missing):
    routes = {key: value for key, value in _gitlab_routes().items() if key != missing}
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    assert forge.change_request_with_thread(7) == (None, f"no route for {missing}")


def test_answers_that_are_not_objects_are_problems(tmp_path):
    pull_path = "repos/o/r/pulls/7"
    routes = {**_forgejo_routes(), pull_path: ([], "")}
    forgejo = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    odd = f"Forgejo answered {pull_path} with something other than an object"
    assert forgejo.change_request_facts(7) == (None, odd)
    approvals_path = "projects/o%2Fr/merge_requests/7/approvals"
    routes = {**_gitlab_routes(), approvals_path: ([], "")}
    gitlab = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    odd = f"GitLab answered {approvals_path} with something other than an object"
    assert gitlab.change_request_facts(7) == (None, odd)
    source_path = "projects/2"
    routes = {**_gitlab_routes(), source_path: ([], "")}
    gitlab = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    odd = f"GitLab answered {source_path} with something other than an object"
    assert gitlab.change_request_with_thread(7) == (None, odd)


@pytest.mark.parametrize("kind", ["github", "forgejo", "gitlab"])
@pytest.mark.parametrize(
    ("verb", "argument", "empty"),
    [
        ("change_request_facts", 7, None),
        ("change_request_with_thread", 7, None),
        ("get_check_results", "abc", ()),
    ],
)
def test_every_read_passes_a_problem_through_with_nothing_read(
    fake_gh, tmp_path, kind, verb, argument, empty
):
    forges = {
        "github": GitHubForge(root=tmp_path, repository="o/r"),
        "forgejo": ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport()),
        "gitlab": GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport()),
    }
    value, problem = getattr(forges[kind], verb)(argument)
    assert value == empty
    if kind == "github":
        assert problem.endswith(": no scripted answer")
    else:
        assert problem.startswith("no route for ")
