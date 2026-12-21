# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter pages the review threads on a branch's open change requests."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh import forge_github
from vibey.infrastructure.gh.forge_forgejo import ForgejoForge
from vibey.infrastructure.gh.forge_github import GitHubForge
from vibey.infrastructure.gh.forge_gitlab import GitLabForge
from vibey.infrastructure.gh.gh_transport import GhTransport

QUERY = """
query($owner:String!,$name:String!,$branch:String!,$after:String){
  repository(owner:$owner,name:$name){
    pullRequests(headRefName:$branch,states:OPEN,first:2){
      nodes{
        number
        reviewThreads(first:100,after:$after){
          pageInfo{hasNextPage endCursor}
          nodes{
            isResolved
            comments(first:1){nodes{path line originalLine body author{login}}}
          }
        }
      }
    }
  }
}
"""
EMPTY = {"data": {"repository": {"pullRequests": {"nodes": []}}}}
ONE_PAGE = {"hasNextPage": False, "endCursor": None}
PULLS = "repos/o/r/pulls?state=open"
REVIEWS = "repos/o/r/pulls/3/reviews"
MRS = "projects/o%2Fr/merge_requests?state=opened&source_branch=feat%2Fthing"
DISCUSSIONS = "projects/o%2Fr/merge_requests/2/discussions"


def _base_argv(owner: str = "o", name: str = "r") -> list[str]:
    return [
        "api",
        "graphql",
        "--raw-field",
        f"query={QUERY}",
        "--raw-field",
        f"owner={owner}",
        "--raw-field",
        f"name={name}",
        "--raw-field",
        "branch=feat/thing",
    ]


def test_github_thread_page_is_flattens_query_and_reports_like_flatten(
    fake_gh, tmp_path, monkeypatch
):
    assert forge_github.REVIEW_THREADS_QUERY == QUERY
    cwd = str(tmp_path.resolve())
    envelope = {"data": {"repository": {"pullRequests": {"nodes": []}}}, "errors": []}
    forge = GitHubForge(root=tmp_path, repository="o/r")

    argv = _base_argv()
    fake_gh.script({" ".join(argv): {"out": json.dumps(envelope)}})
    assert forge.review_thread_page("feat/thing", "") == (envelope, "")
    assert fake_gh.invocations() == [{"argv": argv, "cwd": cwd, "stdin": None}]

    fake_gh.forget()
    paged = [*argv, "--raw-field", "after=c1"]
    fake_gh.script({" ".join(paged): {"out": json.dumps(envelope)}})
    assert forge.review_thread_page("feat/thing", "c1") == (envelope, "")
    assert fake_gh.invocations()[0]["argv"][-2:] == ["--raw-field", "after=c1"]

    fake_gh.script({" ".join(argv): {"out": "[]"}})
    assert forge.review_thread_page("feat/thing", "") == (
        {},
        "`gh api graphql` returned a JSON list where an object was expected",
    )

    fake_gh.script({" ".join(argv): {"err": "HTTP 401\nBad credentials\n", "code": 1}})
    assert forge.review_thread_page("feat/thing", "") == (
        {},
        "`gh api graphql` failed: Bad credentials",
    )

    absent = GhTransport(executable="gh-not-installed")
    missing = GitHubForge(root=tmp_path, repository="o/r", transport=absent)
    assert missing.review_thread_page("feat/thing", "") == (
        {},
        "the GitHub CLI (`gh-not-installed`) is not installed",
    )

    monkeypatch.setenv("GH_REPO", "p/q")
    unbound = argv.copy()
    unbound[5], unbound[7] = "owner=p", "name=q"
    fake_gh.forget()
    fake_gh.script({" ".join(unbound): {"out": json.dumps(envelope)}})
    assert GitHubForge(root=tmp_path).review_thread_page("feat/thing", "") == (envelope, "")


def test_github_thread_page_stops_when_the_repository_is_unnamed(fake_gh, tmp_path, monkeypatch):
    monkeypatch.delenv("GH_REPO", raising=False)
    value, problem = GitHubForge(root=tmp_path).review_thread_page("feat/thing", "")
    assert value == {} and problem
    assert all("graphql" not in call["argv"] for call in fake_gh.invocations())


def _comment(comment_id: int, **fields):
    base = {
        "id": comment_id,
        "path": "a.py",
        "position": 3,
        "original_position": 3,
        "created_at": "2026-09-01T10:00:00Z",
        "resolver": None,
        "user": {"login": "alice"},
        "body": "first",
    }
    return {**base, **fields}


def _node(path, line, original, body, login, resolved):
    comment = {
        "path": path,
        "line": line,
        "originalLine": original,
        "body": body,
        "author": {"login": login},
    }
    return {"isResolved": resolved, "comments": {"nodes": [comment]}}


def _forgejo(tmp_path, pulls) -> ForgejoForge:
    routes = {
        f"{PULLS}&page=1&limit=50": (pulls, ""),
        f"{PULLS}&page=2&limit=50": ([], ""),
        f"{REVIEWS}?page=1&limit=50": ([{"id": 11}, {"id": 12}], ""),
        f"{REVIEWS}?page=2&limit=50": ([], ""),
        f"{REVIEWS}/11/comments": (
            [
                _comment(101),
                _comment(
                    102,
                    created_at="2026-09-01T10:05:00Z",
                    resolver={"login": "bob"},
                    user={"login": "bob"},
                    body="done",
                ),
            ],
            "",
        ),
        f"{REVIEWS}/12/comments": (
            [
                _comment(
                    103,
                    path="b.py",
                    position=None,
                    original_position=7,
                    created_at="2026-09-01T09:00:00Z",
                    user={"username": "carol"},
                    body="outdated",
                )
            ],
            "",
        ),
    }
    return ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))


def test_forgejo_thread_page_groups_comments_and_marks_resolution(tmp_path):
    head = {"ref": "feat/thing"}
    pulls = [
        {"number": 5, "head": head},
        {"number": 3, "head": head},
        {"number": 9, "head": {"ref": "other"}},
    ]
    threads = [
        _node("b.py", None, 7, "outdated", "carol", False),
        _node("a.py", 3, 3, "first", "alice", True),
    ]
    sibling = {"number": 5, "reviewThreads": {"pageInfo": ONE_PAGE, "nodes": []}}
    both = {"number": 3, "reviewThreads": {"pageInfo": ONE_PAGE, "nodes": threads}}
    forge = _forgejo(tmp_path, pulls)
    page, problem = forge.review_thread_page("feat/thing", "")
    assert problem == ""
    assert page["data"]["repository"]["pullRequests"]["nodes"] == [both, sibling]
    assert forge.review_thread_page("feat/thing", "c1") == (page, "")

    alone, _ = _forgejo(tmp_path, pulls[1:]).review_thread_page("feat/thing", "")
    assert alone["data"]["repository"]["pullRequests"]["nodes"] == [both]

    none = _forgejo(tmp_path, [pulls[2]])
    assert none.review_thread_page("feat/thing", "") == (EMPTY, "")
    assert not any("reviews" in call[0] for call in none.transport.calls)


def _note(body, login, *, resolved=None, position=None):
    note = {"body": body, "author": {"username": login}}
    if resolved is not None:
        note.update({"resolvable": True, "resolved": resolved})
    if position is not None:
        note["position"] = position
    return note


def _gitlab(tmp_path, requests) -> GitLabForge:
    gone = {"new_path": None, "old_path": "gone.py", "new_line": None, "old_line": 9}
    where = {"new_path": "a.py", "new_line": 3, "old_line": 2}
    discussions = [
        {"notes": [_note("plain", "dan")]},
        {"notes": []},
        {
            "notes": [
                _note("rename this", "alice", resolved=True, position=where),
                _note("done", "bob", resolved=True),
            ]
        },
        {"notes": [_note("and this", "alice", resolved=False, position=gone)]},
    ]
    routes = {
        f"{MRS}&page=1&per_page=100": (requests, ""),
        f"{DISCUSSIONS}?page=1&per_page=100": (discussions, ""),
    }
    return GitLabForge(
        root=tmp_path,
        repository="o/r",
        transport=RoutedTransport(routes),
        host="gitlab.example",
    )


def test_gitlab_thread_page_reads_resolvable_discussions(tmp_path):
    threads = [
        _node("a.py", 3, 2, "rename this", "alice", True),
        _node("gone.py", None, 9, "and this", "alice", False),
    ]
    sibling = {"number": 4, "reviewThreads": {"pageInfo": ONE_PAGE, "nodes": []}}
    first = {"number": 2, "reviewThreads": {"pageInfo": ONE_PAGE, "nodes": threads}}
    page, problem = _gitlab(tmp_path, [{"iid": 4}, {"iid": 2}]).review_thread_page("feat/thing", "")
    assert problem == ""
    assert page["data"]["repository"]["pullRequests"]["nodes"] == [first, sibling]

    alone, _ = _gitlab(tmp_path, [{"iid": 2}]).review_thread_page("feat/thing", "c1")
    assert alone["data"]["repository"]["pullRequests"]["nodes"] == [first]

    assert _gitlab(tmp_path, []).review_thread_page("feat/thing", "") == (EMPTY, "")


@pytest.mark.parametrize(
    "which", ["forgejo-pulls", "forgejo-reviews", "gitlab-mrs", "gitlab-notes"]
)
def test_every_thread_page_read_passes_a_problem_through(tmp_path, which):
    if which == "forgejo-pulls":
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport({}))
    elif which == "forgejo-reviews":
        routes = {
            f"{PULLS}&page=1&limit=50": ([{"number": 3, "head": {"ref": "feat/thing"}}], ""),
            f"{PULLS}&page=2&limit=50": ([], ""),
        }
        transport = RoutedTransport(routes)
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    elif which == "gitlab-mrs":
        transport = RoutedTransport({})
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    else:
        routes = {f"{MRS}&page=1&per_page=100": ([{"iid": 2}], "")}
        transport = RoutedTransport(routes)
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    value, problem = forge.review_thread_page("feat/thing", "")
    assert value == {} and problem.startswith("no route for ")
