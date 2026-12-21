# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter readies, closes, comments on and updates change requests."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

NOT_FOUND = "no route for "
NOT_A_FORK = "the change request names no fork repository"
GITLAB_REFUSAL = (
    "gitlab does not support update_change_request_branch: GitLab can only rebase a merge "
    "request's source branch server-side, which rewrites it"
)


def _bodies(transport):
    return [json.loads(call[2]) for call in transport.calls if len(call) > 2 and call[2]]


def test_forgejo_actions_route_and_send_json(tmp_path):
    routes = {
        "repos/o/r/issues/5/comments POST": ({"id": 1}, ""),
        "repos/o/r/pulls/5 PATCH": ({}, ""),
        "repos/o/r/pulls/5/update?style=merge POST": ({}, ""),
    }
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.comment_on_change_request(5, "hi") == (True, "")
    assert forge.close_change_request(5) == (True, "")
    assert forge.update_change_request_branch(5) == (True, "")
    assert _bodies(transport) == [{"body": "hi"}, {"state": "closed"}]
    assert transport.calls[-1] == ("repos/o/r/pulls/5/update?style=merge", "POST", "")


def _forgejo_ready(tmp_path, pull, **fields):
    routes = {"repos/o/r/pulls/5": (pull, ""), "repos/o/r/pulls/5 PATCH": ({}, "")}
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport, **fields)
    return forge, transport


def test_forgejo_mark_ready_strips_wip_and_skips_a_ready_pull(tmp_path):
    for title in ("WIP: Add x", "  [wip]  Add x"):
        forge, transport = _forgejo_ready(tmp_path, {"title": title, "draft": True})
        assert forge.mark_ready(5) == (True, "")
        assert _bodies(transport) == [{"title": "Add x"}]
    forge, transport = _forgejo_ready(tmp_path, {"title": "Add x", "draft": False})
    assert forge.mark_ready(5) == (True, "")
    assert transport.calls == [("repos/o/r/pulls/5",)]
    forge, transport = _forgejo_ready(tmp_path, {"title": "Add x", "draft": True})
    assert forge.mark_ready(5) == (True, "")
    assert _bodies(transport) == [{"title": "Add x"}]
    forge, transport = _forgejo_ready(tmp_path, {"title": "Draft: Add x"}, wip_prefixes=("Draft:",))
    assert forge.mark_ready(5) == (True, "")
    assert _bodies(transport) == [{"title": "Add x"}]
    forge, transport = _forgejo_ready(tmp_path, [])
    odd = (False, "Forgejo did not answer pull request 5 as an object")
    assert forge.mark_ready(5) == odd
    assert _bodies(transport) == []


def test_gitlab_actions_route_and_refuse_update_branch(tmp_path):
    routes = {
        "projects/o%2Fr/merge_requests/5/notes POST": ({"id": 1}, ""),
        "projects/o%2Fr/merge_requests/5 PUT": ({}, ""),
    }
    transport = RoutedTransport(routes)
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.comment_on_change_request(5, "hi") == (True, "")
    assert forge.close_change_request(5) == (True, "")
    assert _bodies(transport) == [{"body": "hi"}, {"state_event": "close"}]
    fresh = RoutedTransport()
    refusing = GitLabForge(root=tmp_path, repository="o/r", transport=fresh)
    assert refusing.update_change_request_branch(5) == (False, GITLAB_REFUSAL)
    assert fresh.calls == []


def test_gitlab_mark_ready_strips_draft(tmp_path):
    def forge_for(request):
        routes = {
            "projects/o%2Fr/merge_requests/5": (request, ""),
            "projects/o%2Fr/merge_requests/5 PUT": ({}, ""),
        }
        transport = RoutedTransport(routes)
        return GitLabForge(root=tmp_path, repository="o/r", transport=transport), transport

    for title in ("Draft: Add x", "[Draft] Add x", "(draft) Add x"):
        forge, transport = forge_for({"title": title})
        assert forge.mark_ready(5) == (True, "")
        assert _bodies(transport) == [{"title": "Add x"}]
    forge, transport = forge_for({"title": "Add x", "draft": False})
    assert forge.mark_ready(5) == (True, "")
    assert transport.calls == [("projects/o%2Fr/merge_requests/5",)]
    forge, transport = forge_for({"title": "Add x", "draft": True})
    assert forge.mark_ready(5) == (True, "")
    assert _bodies(transport) == [{"title": "Add x"}]
    forge, _ = forge_for([])
    odd = (False, "GitLab did not answer merge request 5 as an object")
    assert forge.mark_ready(5) == odd


@pytest.mark.parametrize("bound", [False, True])
def test_github_ready_close_comment_argvs(fake_gh, tmp_path, bound):
    forge = GitHubForge(root=tmp_path, repository="o/r" if bound else "")
    scope = ["--repo", "o/r"] if bound else []
    cases = [
        (forge.mark_ready, (5,), ["pr", "ready", "5", *scope], "gh pr ready"),
        (forge.close_change_request, (5,), ["pr", "close", "5", *scope], "gh pr close"),
        (
            forge.comment_on_change_request,
            (5, "hi there"),
            ["pr", "comment", "5", *scope, "--body", "hi there"],
            "gh pr comment",
        ),
    ]
    for verb, args, argv, label in cases:
        key = " ".join(argv)
        fake_gh.script({key: {"out": "ok"}})
        fake_gh.forget()
        assert verb(*args) == (True, "")
        expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
        assert fake_gh.invocations() == expected
        fake_gh.script({key: {"err": "denied\n", "code": 1}})
        assert verb(*args) == (False, "denied")
        fake_gh.script({key: {"code": 1}})
        assert verb(*args) == (False, f"`{label}` exited 1")


def test_github_update_branch_reports_the_last_stderr_line_or_refused(
    fake_gh, tmp_path, monkeypatch
):
    monkeypatch.setenv("GH_REPO", "o/r")
    key = "api repos/o/r/pulls/5/update-branch --method PUT"
    forge = GitHubForge(root=tmp_path)
    fake_gh.script({key: {"out": "{}"}})
    assert forge.update_change_request_branch(5) == (True, "")
    argv = ["api", "repos/o/r/pulls/5/update-branch", "--method", "PUT"]
    assert fake_gh.invocations()[-1]["argv"] == argv
    for err, expected in (
        ("first\nlast line\n", "last line"),
        ("   \n", "refused"),
        ("", "refused"),
    ):
        fake_gh.script({key: {"err": err, "code": 1}})
        assert forge.update_change_request_branch(5) == (False, expected)
    bound = GitHubForge(root=tmp_path, repository="a/b")
    fake_gh.script({"api repos/a/b/pulls/5/update-branch --method PUT": {"out": "{}"}})
    assert bound.update_change_request_branch(5) == (True, "")
    monkeypatch.delenv("GH_REPO", raising=False)
    fake_gh.script({"repo view --json nameWithOwner": {"err": "boom\n", "code": 1}})
    fake_gh.forget()
    failed = (False, "gh repo view --json nameWithOwner: boom")
    assert forge.update_change_request_branch(5) == failed
    assert len(fake_gh.invocations()) == 1


def test_fork_clone_url_per_forge(tmp_path):
    github = GitHubForge(root=tmp_path)
    forgejo = ForgejoForge(root=tmp_path, host="forge.example")
    gitlab = GitLabForge(root=tmp_path)
    assert github.fork_clone_url("alice", "fork") == ("https://github.com/alice/fork.git", "")
    assert forgejo.fork_clone_url("alice", "fork") == ("https://forge.example/alice/fork.git", "")
    assert gitlab.fork_clone_url("alice", "fork") == ("https://gitlab.com/alice/fork.git", "")
    for forge in (github, forgejo, gitlab):
        assert forge.fork_clone_url("", "fork") == ("", NOT_A_FORK)
        assert forge.fork_clone_url("alice", "") == ("", NOT_A_FORK)


@pytest.mark.parametrize("kind", ["forgejo", "gitlab", "github"])
@pytest.mark.parametrize("verb", ["comment", "ready", "close", "update_branch"])
def test_every_action_passes_a_problem_through(kind, verb, tmp_path, monkeypatch):
    if (kind, verb) == ("gitlab", "update_branch"):
        pytest.skip("GitLab's refusal is asserted in its own test")
    monkeypatch.setenv("GH_REPO", "o/r")
    if kind == "github":
        absent = GhTransport(executable="gh-not-installed")
        forge = GitHubForge(root=tmp_path, transport=absent)
    elif kind == "forgejo":
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    else:
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    calls = {
        "comment": lambda: forge.comment_on_change_request(5, "hi"),
        "ready": lambda: forge.mark_ready(5),
        "close": lambda: forge.close_change_request(5),
        "update_branch": lambda: forge.update_change_request_branch(5),
    }
    done, problem = calls[verb]()
    assert done is False
    if kind == "github":
        assert problem == "the GitHub CLI (`gh-not-installed`) is not installed"
    else:
        assert problem.startswith(NOT_FOUND)
