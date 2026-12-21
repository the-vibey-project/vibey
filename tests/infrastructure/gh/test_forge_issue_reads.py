# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter reads an issue, a conversation subject and the open issues."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.models.forge import Forge
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

ISSUE_FIELDS = "number,title,body,state,author,labels,comments,createdAt,url"
SUBJECT_FIELDS = "number,title,body,state,author,labels,comments,url"
REFUSAL = (
    "gitlab does not support subject_facts: GitLab numbers issues and merge requests "
    "separately, so a bare number names no single thread"
)


def _forgejo(tmp_path):
    plain = {
        "number": 7,
        "title": "Plain",
        "body": None,
        "state": "open",
        "user": {"login": "alice"},
        "labels": [{"name": "bug"}, "stray"],
        "pull_request": None,
        "created_at": "2026-01-01T00:00:00Z",
        "html_url": "https://f/o/r/issues/7",
    }
    pull = {
        "number": 8,
        "title": "Pull",
        "state": "closed",
        "user": {"username": "bob"},
        "pull_request": {"merged": False},
    }
    comment = {"id": 1, "html_url": "u", "body": "hi", "user": {"login": "carol"}}
    base = "repos/o/r/issues"
    routes = {
        f"{base}/7": (plain, ""),
        f"{base}/7/comments": ([comment, {"id": 2, "body": "two"}, "junk"], ""),
        f"{base}/8": (pull, ""),
        f"{base}/8/comments": ([], ""),
        f"{base}?state=open&type=issues&page=1&limit=50": ([plain], ""),
        f"{base}?state=open&type=issues&page=2&limit=50": ([], ""),
    }
    transport = RoutedTransport(routes)
    return ForgejoForge(root=tmp_path, repository="o/r", transport=transport)


def test_forgejo_issue_subject_and_open_issues(tmp_path):
    forge = _forgejo(tmp_path)
    issue, problem = forge.issue_facts(7)
    assert problem == "" and issue is not None
    assert set(issue) == set(Forge.ISSUE_FACT_KEYS)
    assert issue["state"] == "OPEN" and issue["body"] == ""
    assert issue["author"] == {"login": "alice"} and issue["labels"] == [{"name": "bug"}]
    assert [c["id"] for c in issue["comments"]] == ["1", "2"]
    assert issue["comments"][0]["author"] == {"login": "carol"}
    assert issue["createdAt"] == "2026-01-01T00:00:00Z" and issue["url"] == "https://f/o/r/issues/7"

    pull, problem = forge.issue_facts(8)
    assert problem == "" and pull is not None
    assert set(pull) == set(Forge.ISSUE_FACT_KEYS) | {"pull_request"}
    assert pull["state"] == "CLOSED" and pull["author"] == {"login": "bob"}

    subject, _ = forge.subject_facts(8)
    assert subject is not None and set(subject) == set(Forge.SUBJECT_FACT_KEYS)
    assert subject["isPullRequest"] is True
    plain, _ = forge.subject_facts(7)
    assert plain is not None and plain["isPullRequest"] is False

    listed, problem = forge.open_issues(limit=5)
    assert problem == "" and listed == (issue,)


def test_forgejo_reports_a_malformed_issue_or_comment_listing(tmp_path):
    base = "repos/o/r/issues"
    routes = {
        f"{base}/1": ([], ""),
        f"{base}/2": ({"number": 2}, ""),
        f"{base}/2/comments": ({}, ""),
        f"{base}?state=open&type=issues&page=1&limit=50": ([{"number": 2}], ""),
        f"{base}?state=open&type=issues&page=2&limit=50": ([], ""),
    }
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    assert forge.issue_facts(1) == (
        None,
        f"Forgejo answered {base}/1 with something other than an object",
    )
    expected = f"Forgejo answered {base}/2/comments with something other than a list"
    assert forge.issue_facts(2) == (None, expected)
    assert forge.open_issues(limit=3) == ((), expected)


def test_gitlab_issue_reads_and_refuses_subject_facts(tmp_path):
    raw = {
        "iid": 7,
        "title": "T",
        "state": "opened",
        "description": None,
        "author": {"username": "bob"},
        "labels": ["bug"],
        "created_at": "c",
        "web_url": "w",
    }
    notes = [
        {"id": 1, "system": True, "body": "assigned"},
        {
            "id": 2,
            "body": "hi",
            "author": {"username": "x"},
            "noteable_type": "Issue",
            "noteable_iid": 7,
        },
    ]
    base = "projects/o%2Fr/issues"
    routes = {
        f"{base}/7": (raw, ""),
        f"{base}/7/notes?sort=asc&page=1&per_page=100": (notes, ""),
        f"{base}?state=opened&page=1&per_page=100": ([raw], ""),
    }
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    issue, problem = forge.issue_facts(7)
    assert problem == "" and issue is not None
    assert set(issue) == set(Forge.ISSUE_FACT_KEYS)
    assert issue["body"] == "" and issue["number"] == 7 and issue["state"] == "OPEN"
    assert issue["labels"] == [{"name": "bug"}] and issue["author"] == {"login": "bob"}
    (comment,) = issue["comments"]
    assert comment["noteable_type"] == "Issue" and comment["noteable_iid"] == 7
    assert forge.open_issues(limit=5) == ((issue,), "")

    fresh = RoutedTransport()
    refused = GitLabForge(root=tmp_path, repository="o/r", transport=fresh)
    assert refused.subject_facts(7) == (None, REFUSAL)
    assert fresh.calls == []


def test_gitlab_reports_a_malformed_issue_or_note_listing(tmp_path):
    base = "projects/o%2Fr/issues"
    routes = {
        f"{base}/1": ([], ""),
        f"{base}/2": ({"iid": 2}, ""),
        f"{base}?state=opened&page=1&per_page=100": ([{"iid": 2}], ""),
    }
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    assert forge.issue_facts(1) == (
        None,
        f"GitLab answered {base}/1 with something other than an object",
    )
    problem = "no route for projects/o%2Fr/issues/2/notes?sort=asc&page=1&per_page=100"
    assert forge.issue_facts(2) == (None, problem)
    assert forge.open_issues(limit=3) == ((), problem)


@pytest.mark.parametrize("bound", [False, True])
def test_github_issue_and_subject_reads_are_todays_argv(fake_gh, tmp_path, bound):
    forge = GitHubForge(root=tmp_path, repository="o/r" if bound else "")
    scope = ["--repo", "o/r"] if bound else []
    cwd = str(tmp_path.resolve())
    issue_argv = ["issue", "view", "7", *scope, "--json", ISSUE_FIELDS]
    subject_argv = ["issue", "view", "7", *scope, "--json", SUBJECT_FIELDS]
    fake_gh.script({" ".join(issue_argv): {"out": json.dumps({"number": 7})}})
    assert forge.issue_facts(7) == ({"number": 7}, "")
    assert fake_gh.invocations() == [{"argv": issue_argv, "cwd": cwd, "stdin": None}]
    fake_gh.script({" ".join(issue_argv): {"out": "[]"}})
    expected = (None, "`gh issue view` returned JSON that is not an object")
    assert forge.issue_facts(7) == expected

    pull = json.dumps({"number": 7, "url": "https://github.com/o/r/pull/7"})
    fake_gh.script({" ".join(subject_argv): {"out": pull}})
    subject, _ = forge.subject_facts(7)
    assert subject is not None and subject["isPullRequest"] is True
    issue = json.dumps({"number": 7, "url": "https://github.com/o/r/issues/7"})
    fake_gh.script({" ".join(subject_argv): {"out": issue}})
    subject, _ = forge.subject_facts(7)
    assert subject is not None and subject["isPullRequest"] is False
    fake_gh.script({" ".join(subject_argv): {"out": "[]"}})
    assert forge.subject_facts(7) == expected


def test_github_open_issues_listing(fake_gh, tmp_path):
    forge = GitHubForge(root=tmp_path, repository="o/r")
    argv = [
        "issue",
        "list",
        "--repo",
        "o/r",
        "--state",
        "open",
        "--limit",
        "5",
        "--json",
        ISSUE_FIELDS,
    ]
    key = " ".join(argv)
    fake_gh.script({key: {"out": '[{"number": 1}, "x"]'}})
    assert forge.open_issues(limit=5) == (({"number": 1},), "")
    assert fake_gh.invocations()[0]["argv"] == argv
    fake_gh.script({key: {"out": "null"}})
    assert forge.open_issues(limit=5) == ((), "")
    fake_gh.script({key: {"out": "{}"}})
    assert forge.open_issues(limit=5) == ((), "`gh issue list` returned JSON that is not a list")


# GitLab's `subject_facts` is not here: it refuses without asking, so it passes nothing through.
@pytest.mark.parametrize(
    ("kind", "verb"),
    [
        (kind, verb)
        for kind in ("forgejo", "gitlab", "github")
        for verb in ("issue", "subject", "open")
        if (kind, verb) != ("gitlab", "subject")
    ],
)
def test_every_issue_read_passes_a_problem_through(kind, verb, tmp_path):
    if kind == "github":
        absent = GhTransport(executable="gh-not-installed")
        forge = GitHubForge(root=tmp_path, repository="o/r", transport=absent)
    elif kind == "forgejo":
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    else:
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    if verb == "issue":
        value, problem = forge.issue_facts(7)
        assert value is None
    elif verb == "subject":
        value, problem = forge.subject_facts(7)
        assert value is None
    else:
        value, problem = forge.open_issues(limit=3)
        assert value == ()
    if kind == "github":
        assert problem == "the GitHub CLI (`gh-not-installed`) is not installed"
    else:
        assert problem.startswith("no route for ")


def test_forgejo_reports_a_comment_listing_that_cannot_be_read(tmp_path):
    routes = {"repos/o/r/issues/3": ({"number": 3}, "")}
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    expected = (None, "no route for repos/o/r/issues/3/comments")
    assert forge.issue_facts(3) == expected
    assert forge.subject_facts(3) == expected
