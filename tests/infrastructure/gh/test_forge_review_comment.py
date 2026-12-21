# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter reads one review comment on a change request."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.models.forge import Forge
from vibey.infrastructure.gh.services.forgejo_facts import ForgejoFacts
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_facts import GitLabFacts
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

PULL_URL = "https://forgejo.example/o/r/pulls/7"
REVIEWS = "repos/o/r/pulls/7/reviews"
NOTE_PATH = "projects/o%2Fr/merge_requests/7/notes/31"


def _raw(comment_id: int, login: str = "alice") -> dict:
    return {
        "id": comment_id,
        "body": "b",
        "user": {"login": login},
        "path": "a.py",
        "position": 3,
        "original_position": 2,
        "diff_hunk": "@@ -1 +1 @@",
        "pull_request_url": PULL_URL,
        "resolver": None,
    }


def _mapped(comment_id: int, login: str = "alice") -> dict:
    return {
        "id": comment_id,
        "body": "b",
        "user": {"login": login},
        "path": "a.py",
        "line": 3,
        "original_line": 2,
        "diff_hunk": "@@ -1 +1 @@",
        "pull_request_url": PULL_URL,
    }


def _forgejo(tmp_path, routes: dict) -> ForgejoForge:
    return ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))


def _gitlab(tmp_path, routes: dict) -> GitLabForge:
    return GitLabForge(
        root=tmp_path,
        repository="o/r",
        transport=RoutedTransport(routes),
        host="gitlab.example",
    )


def test_review_comment_mappings_have_exactly_the_schema():
    forgejo = ForgejoFacts().review_comment(_raw(31))
    assert forgejo == _mapped(31)
    assert set(forgejo) == set(Forge.REVIEW_COMMENT_KEYS)

    spare = ForgejoFacts().review_comment({"id": 5, "user": {"username": "bob"}})
    assert spare["user"] == {"login": "bob"} and spare["line"] is None and spare["path"] == ""

    note = {
        "id": 31,
        "body": "n",
        "author": {"username": "carol"},
        "position": {"new_path": "a.py", "new_line": 4, "old_line": 3},
    }
    url = "https://gitlab.example/o/r/-/merge_requests/7"
    gitlab = GitLabFacts().review_comment(note, url)
    assert set(gitlab) == set(Forge.REVIEW_COMMENT_KEYS)
    assert gitlab["path"] == "a.py" and gitlab["line"] == 4 and gitlab["original_line"] == 3
    assert gitlab["user"] == {"login": "carol"} and gitlab["diff_hunk"] == ""
    assert gitlab["pull_request_url"] == url

    bare = GitLabFacts().review_comment({"id": 9}, url)
    assert set(bare) == set(Forge.REVIEW_COMMENT_KEYS)
    assert bare["path"] == "" and bare["line"] is None and bare["original_line"] is None


def test_forgejo_review_comment_walks_the_pull_requests_reviews(tmp_path):
    routes = {
        f"{REVIEWS}?page=1&limit=50": ([{"id": 1}, {"id": 2}], ""),
        f"{REVIEWS}?page=2&limit=50": ([], ""),
        f"{REVIEWS}/1/comments": ([_raw(30, "bob"), "junk"], ""),
        f"{REVIEWS}/2/comments": ([_raw(31)], ""),
    }
    forge = _forgejo(tmp_path, routes)
    assert forge.review_comment(7, "31") == (_mapped(31), "")
    assert forge.review_comment(7, "99") == (None, "review comment 99 is not on #7")


def test_gitlab_review_comment_reads_the_note(tmp_path):
    note = {"id": 31, "body": "n", "author": {"username": "carol"}}
    forge = _gitlab(tmp_path, {NOTE_PATH: (note, "")})
    value, problem = forge.review_comment(7, "31")
    assert problem == "" and value is not None
    assert value["pull_request_url"] == "https://gitlab.example/o/r/-/merge_requests/7"

    listed = _gitlab(tmp_path, {NOTE_PATH: ([], "")})
    assert listed.review_comment(7, "31") == (
        None,
        f"GitLab answered {NOTE_PATH} with something other than an object",
    )


@pytest.mark.parametrize("bound", [True, False])
def test_github_review_comment_reads_the_repository_wide_endpoint(
    fake_gh, tmp_path, monkeypatch, bound
):
    monkeypatch.setenv("GH_REPO", "o/r")
    name = "x/y" if bound else "o/r"
    argv = ["api", f"repos/{name}/pulls/comments/31"]
    cwd = str(tmp_path.resolve())
    forge = GitHubForge(root=tmp_path, repository="x/y" if bound else "")

    fake_gh.script({" ".join(argv): {"out": json.dumps({"id": 31})}})
    assert forge.review_comment(7, "31") == ({"id": 31}, "")
    assert fake_gh.invocations() == [{"argv": argv, "cwd": cwd, "stdin": None}]

    fake_gh.script({" ".join(argv): {"out": "[]"}})
    assert forge.review_comment(7, "31") == (
        None,
        "`gh api` returned a review comment that is not an object",
    )

    fake_gh.script({" ".join(argv): {"err": "HTTP 404: Not Found\n", "code": 1}})
    value, problem = forge.review_comment(7, "31")
    assert value is None
    assert problem == f"gh api repos/{name}/pulls/comments/31: HTTP 404: Not Found"


def test_every_review_comment_read_passes_a_problem_through(tmp_path):
    value, problem = _forgejo(tmp_path, {}).review_comment(7, "31")
    assert value is None and problem.startswith("no route for ")

    reviews = {
        f"{REVIEWS}?page=1&limit=50": ([{"id": 1}], ""),
        f"{REVIEWS}?page=2&limit=50": ([], ""),
    }
    failing = {**reviews, f"{REVIEWS}/1/comments": ([], "Forgejo API error 500: boom")}
    assert _forgejo(tmp_path, failing).review_comment(7, "31") == (
        None,
        "Forgejo API error 500: boom",
    )

    odd = {**reviews, f"{REVIEWS}/1/comments": ({}, "")}
    assert _forgejo(tmp_path, odd).review_comment(7, "31") == (
        None,
        f"Forgejo answered {REVIEWS}/1/comments with something other than a list",
    )

    assert _gitlab(tmp_path, {}).review_comment(7, "31") == (None, f"no route for {NOTE_PATH}")

    absent = GhTransport(executable="gh-not-installed")
    forge = GitHubForge(root=tmp_path, repository="o/r", transport=absent)
    assert forge.review_comment(7, "31") == (
        None,
        "the GitHub CLI (`gh-not-installed`) is not installed",
    )


def test_github_review_comment_reports_an_unnamed_repository(fake_gh, tmp_path, monkeypatch):
    monkeypatch.delenv("GH_REPO", raising=False)
    fake_gh.script({"repo view --json nameWithOwner": {"err": "no repo\n", "code": 1}})
    forge = GitHubForge(root=tmp_path)
    assert forge.review_comment(7, "31") == (
        None,
        "gh repo view --json nameWithOwner: no repo",
    )
