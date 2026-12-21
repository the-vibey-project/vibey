# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The change-request text reads: title and body, comment bodies and changed paths."""

from __future__ import annotations

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge


def test_github_text_reproduces_promotions_messages(fake_gh, tmp_path):
    fake_gh.script(
        {
            "pr view 7 --json title,body": {"out": '{"title": "T", "body": "B"}'},
            "pr view 8 --json title,body": {"out": '{"title": null}'},
            "pr view 9 --json title,body": {"err": "x  y\n", "code": 1},
            "pr view 10 --json title,body": {"code": 1},
            "pr view 11 --json title,body": {"out": "null"},
            "pr view 12 --json title,body": {"out": "not json"},
            "pr view 13 --json title,body": {"err": "a " * 200, "code": 1},
            "pr view 7 --repo o/r --json title,body": {"out": '{"title": "T"}'},
        }
    )
    forge = GitHubForge(root=tmp_path)
    assert forge.change_request_text(7) == (("T", "B"), "")
    argv = ["pr", "view", "7", "--json", "title,body"]
    expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected
    assert forge.change_request_text(8) == (("", ""), "")
    assert forge.change_request_text(9) == (None, "x y")
    assert forge.change_request_text(10) == (None, "gh pr view exited 1")
    unread = "gh pr view 11 did not return a title and body"
    assert forge.change_request_text(11) == (None, unread)
    not_json = "gh pr view 12 did not return a title and body"
    assert forge.change_request_text(12) == (None, not_json)
    long_detail = " ".join(("a " * 200).split())[:300]
    assert forge.change_request_text(13) == (None, long_detail)
    assert forge.for_repository("o/r").change_request_text(7) == (("T", ""), "")
    bound = ["pr", "view", "7", "--repo", "o/r", "--json", "title,body"]
    assert fake_gh.invocations()[-1]["argv"] == bound
    absent = GhTransport(executable="gh-not-installed")
    missing = GitHubForge(root=tmp_path, transport=absent)
    not_installed = "the GitHub CLI (`gh-not-installed`) is not installed"
    assert missing.change_request_text(7) == (None, not_installed)


def test_github_comment_bodies_return_stdout_and_stderr_together(fake_gh, tmp_path):
    key = "pr view 7 --json comments -q .comments[].body"
    fake_gh.script({key: {"out": "first\nsecond\n", "err": "warn\n"}})
    forge = GitHubForge(root=tmp_path)
    assert forge.change_request_comment_bodies(7) == (("first\nsecond\nwarn\n",), "")
    argv = ["pr", "view", "7", "--json", "comments", "-q", ".comments[].body"]
    expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected
    fake_gh.script({key: {"err": "boom\n", "code": 1}})
    assert forge.change_request_comment_bodies(7) == ((), "boom")
    fake_gh.script({key: {"out": "ignored\n", "code": 1}})
    assert forge.change_request_comment_bodies(7) == ((), "`gh pr view` exited 1")
    bound_key = "pr view 7 --repo o/r --json comments -q .comments[].body"
    fake_gh.script({bound_key: {"out": ""}})
    assert forge.for_repository("o/r").change_request_comment_bodies(7) == (("",), "")
    absent = GhTransport(executable="gh-not-installed")
    missing = GitHubForge(root=tmp_path, transport=absent)
    not_installed = "the GitHub CLI (`gh-not-installed`) is not installed"
    assert missing.change_request_comment_bodies(7) == ((), not_installed)


def test_github_changed_paths_page_with_gh_placeholders(fake_gh, tmp_path):
    key = "api --paginate repos/{owner}/{repo}/pulls/7/files?per_page=100"
    pages = '[{"filename": "a.py"}][{"filename": "b.py", "previous_filename": "old.py"}]'
    fake_gh.script({key: {"out": pages}})
    forge = GitHubForge(root=tmp_path, repository="o/r")
    assert forge.changed_paths(7) == ((("a.py", "b.py", "old.py"), 2), "")
    argv = ["api", "--paginate", "repos/{owner}/{repo}/pulls/7/files?per_page=100"]
    expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected
    unreadable = "`gh api` returned a file listing that could not be read"
    fake_gh.script({key: {"out": '[{"no": 1}]'}})
    no_name = f"{unreadable}: a listed file has no filename: {{'no': 1}}"
    assert forge.changed_paths(7) == (None, no_name)
    fake_gh.script({key: {"out": "oops"}})
    value, problem = forge.changed_paths(7)
    assert value is None and problem.startswith(f"{unreadable}: ")
    fake_gh.script({key: {"err": "HTTP 404\n", "code": 1}})
    assert forge.changed_paths(7) == (None, "HTTP 404")
    fake_gh.script({key: {"code": 1}})
    assert forge.changed_paths(7) == (None, "`gh api` exited 1")
    absent = GhTransport(executable="gh-not-installed")
    missing = GitHubForge(root=tmp_path, transport=absent)
    not_installed = "the GitHub CLI (`gh-not-installed`) is not installed"
    assert missing.changed_paths(7) == (None, not_installed)


def test_forgejo_reads_text_comment_bodies_and_changed_paths(tmp_path):
    pull_path = "repos/o/r/pulls/8"
    files = "repos/o/r/pulls/7/files"
    routes = {
        "repos/o/r/pulls/7": ({"title": "T", "body": None}, ""),
        pull_path: ([], ""),
        "repos/o/r/issues/7/comments": ([{"body": "a"}, {"body": None}], ""),
        f"{files}?page=1&limit=50": (
            [
                {"filename": "a.py"},
                {"filename": "b.py", "previous_filename": "old.py"},
                {"filename": "c.py", "previous_filename": ""},
            ],
            "",
        ),
        f"{files}?page=2&limit=50": ([], ""),
        "repos/o/r/pulls/8/files?page=1&limit=50": ([{"filename": ""}], ""),
        "repos/o/r/pulls/8/files?page=2&limit=50": ([], ""),
    }
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    assert forge.change_request_text(7) == (("T", ""), "")
    odd = f"Forgejo answered {pull_path} with something other than an object"
    assert forge.change_request_text(8) == (None, odd)
    assert forge.change_request_comment_bodies(7) == (("a", ""), "")
    expected = (("a.py", "b.py", "old.py", "c.py"), 3)
    assert forge.changed_paths(7) == (expected, "")
    nameless = "Forgejo listed a changed file without a filename"
    assert forge.changed_paths(8) == (None, nameless)


def test_gitlab_reads_text_comment_bodies_and_changed_paths(tmp_path):
    base = "projects/o%2Fr/merge_requests"
    notes = f"{base}/7/notes?sort=asc&page=1&per_page=100"
    diffs = f"{base}/7/diffs?page=1&per_page=100"
    routes = {
        f"{base}/7": ({"title": "T", "description": "D"}, ""),
        notes: ([{"body": "a", "system": False}, {"body": "merged", "system": True}], ""),
        diffs: (
            [
                {"new_path": "a.py", "old_path": "a.py"},
                {"new_path": "b.py", "old_path": "old.py", "renamed_file": True},
                {"new_path": "c.py", "old_path": "c.py", "renamed_file": True},
            ],
            "",
        ),
        f"{base}/8/diffs?page=1&per_page=100": ([{"old_path": "x"}], ""),
    }
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    assert forge.change_request_text(7) == (("T", "D"), "")
    assert forge.change_request_comment_bodies(7) == (("a",), "")
    expected = (("a.py", "b.py", "old.py", "c.py"), 3)
    assert forge.changed_paths(7) == (expected, "")
    assert forge.changed_paths(8) == (None, "GitLab listed a changed file without a path")


@pytest.mark.parametrize("kind", ["github", "forgejo", "gitlab"])
@pytest.mark.parametrize(
    ("verb", "empty"),
    [
        ("change_request_text", None),
        ("change_request_comment_bodies", ()),
        ("changed_paths", None),
    ],
)
def test_every_text_read_passes_a_problem_through(fake_gh, tmp_path, kind, verb, empty):
    forges = {
        "github": GitHubForge(root=tmp_path, repository="o/r"),
        "forgejo": ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport()),
        "gitlab": GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport()),
    }
    value, problem = getattr(forges[kind], verb)(7)
    assert value == empty
    if kind == "github":
        assert problem == "no scripted answer"
    else:
        assert problem.startswith("no route for ")
