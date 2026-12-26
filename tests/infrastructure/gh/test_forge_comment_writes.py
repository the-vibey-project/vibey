# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter comments on an issue and edits a comment."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

BODY = '<!-- state:{"n":1} -->\ntwo words and "a quote"'
MUTATION = (
    "mutation($id:ID!,$body:String!){updateIssueComment(input:{id:$id,body:$body})"
    "{issueComment{id}}}"
)
PAYLOAD = json.dumps({"body": BODY})


def test_forgejo_comment_writes_route_and_send_json(tmp_path):
    routes = {
        "repos/o/r/issues/7/comments POST": ({}, ""),
        "repos/o/r/issues/comments/41 PATCH": ({}, ""),
    }
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.comment_on_issue(7, BODY) == (True, "")
    assert forge.update_comment({"id": "41"}, BODY) == (True, "")
    assert transport.calls == [
        ("repos/o/r/issues/7/comments", "POST", PAYLOAD),
        ("repos/o/r/issues/comments/41", "PATCH", PAYLOAD),
    ]
    assert forge.update_comment({"id": "IC_x"}, BODY) == (False, "comment has no ID")
    assert forge.update_comment({}, BODY) == (False, "comment has no ID")
    assert len(transport.calls) == 2


def test_gitlab_comment_writes_route_by_noteable_type(tmp_path):
    routes = {
        "projects/o%2Fr/issues/7/notes POST": ({}, ""),
        "projects/o%2Fr/issues/7/notes/5 PUT": ({}, ""),
        "projects/o%2Fr/merge_requests/3/notes/6 PUT": ({}, ""),
    }
    transport = RoutedTransport(routes)
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.comment_on_issue(7, BODY) == (True, "")
    issue_note = {"id": "5", "noteable_type": "Issue", "noteable_iid": 7}
    assert forge.update_comment(issue_note, BODY) == (True, "")
    merge_note = {"id": "6", "noteable_type": "MergeRequest", "noteable_iid": 3}
    assert forge.update_comment(merge_note, BODY) == (True, "")
    assert transport.calls == [
        ("projects/o%2Fr/issues/7/notes", "POST", PAYLOAD),
        ("projects/o%2Fr/issues/7/notes/5", "PUT", PAYLOAD),
        ("projects/o%2Fr/merge_requests/3/notes/6", "PUT", PAYLOAD),
    ]
    assert forge.update_comment({"id": "5", "noteable_type": "Issue"}, BODY) == (
        False,
        "comment has no ID",
    )
    assert len(transport.calls) == 3


@pytest.mark.parametrize("bound", [False, True])
def test_github_comment_on_issue_is_todays_argv(fake_gh, tmp_path, bound):
    forge = GitHubForge(root=tmp_path, repository="o/r" if bound else "")
    scope = ["--repo", "o/r"] if bound else []
    argv = ["issue", "comment", "7", *scope, "--body", "B"]
    cwd = str(tmp_path.resolve())
    fake_gh.script({" ".join(argv): {"out": "ok"}})
    assert forge.comment_on_issue(7, "B") == (True, "")
    assert fake_gh.invocations() == [{"argv": argv, "cwd": cwd, "stdin": None}]
    fake_gh.script({" ".join(argv): {"err": "boom\n", "code": 1}})
    assert forge.comment_on_issue(7, "B") == (False, "boom")
    fake_gh.script({" ".join(argv): {"code": 1}})
    assert forge.comment_on_issue(7, "B") == (False, "`gh issue comment` exited 1")


def test_github_update_comment_is_the_state_comments_rest_or_graphql_edit(
    fake_gh, monkeypatch, tmp_path
):
    assert GitHubForge.UPDATE_COMMENT_MUTATION == MUTATION
    forge = GitHubForge(root=tmp_path, repository="o/r")
    rest = ["api", "repos/o/r/issues/comments/9", "--method", "PATCH", "--field", f"body={BODY}"]
    graphql = [
        "api",
        "graphql",
        "--field",
        f"query={MUTATION}",
        "--field",
        "id=IC_node",
        "--field",
        f"body={BODY}",
    ]
    cwd = str(tmp_path.resolve())
    fake_gh.script({" ".join(rest): {}, " ".join(graphql): {}})
    assert forge.update_comment({"databaseId": 9}, BODY) == (True, "")
    assert forge.update_comment({"databaseId": None, "id": "IC_node"}, BODY) == (True, "")
    wanted = [
        {"argv": rest, "cwd": cwd, "stdin": None},
        {"argv": graphql, "cwd": cwd, "stdin": None},
    ]
    assert fake_gh.invocations() == wanted

    monkeypatch.setenv("GH_REPO", "o/r")
    fake_gh.forget()
    unbound = GitHubForge(root=tmp_path)
    assert unbound.update_comment({"databaseId": 9}, BODY) == (True, "")
    assert fake_gh.invocations() == [{"argv": rest, "cwd": cwd, "stdin": None}]

    fake_gh.forget()
    assert forge.update_comment({"databaseId": None}, BODY) == (False, "comment has no ID")
    assert fake_gh.invocations() == []

    fake_gh.script({" ".join(rest): {"err": "HTTP 422\n", "code": 1}})
    assert forge.update_comment({"databaseId": 9}, BODY) == (False, "HTTP 422")
    fake_gh.script({" ".join(rest): {"code": 1}})
    assert forge.update_comment({"databaseId": 9}, BODY) == (False, "`gh api` exited 1")


def test_a_repository_that_cannot_be_named_stops_a_rest_edit(fake_gh, monkeypatch, tmp_path):
    monkeypatch.delenv("GH_REPO", raising=False)
    fake_gh.script({"repo view --json nameWithOwner": {"err": "no repo\n", "code": 1}})
    forge = GitHubForge(root=tmp_path)
    done, problem = forge.update_comment({"databaseId": 9}, BODY)
    assert done is False and problem


@pytest.mark.parametrize(
    ("kind", "verb", "expected"),
    [
        ("forgejo", "comment", "no route for repos/o/r/issues/7/comments POST"),
        ("forgejo", "update", "no route for repos/o/r/issues/comments/41 PATCH"),
        ("gitlab", "comment", "no route for projects/o%2Fr/issues/7/notes POST"),
        ("gitlab", "update", "no route for projects/o%2Fr/issues/7/notes/5 PUT"),
        ("github", "comment", "the GitHub CLI (`gh-not-installed`) is not installed"),
        ("github", "update", "the GitHub CLI (`gh-not-installed`) is not installed"),
        ("github", "node", "the GitHub CLI (`gh-not-installed`) is not installed"),
    ],
)
def test_every_comment_write_passes_a_problem_through(kind, verb, expected, tmp_path):
    if kind == "forgejo":
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
        comment = {"id": "41"}
    elif kind == "gitlab":
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
        comment = {"id": "5", "noteable_type": "Issue", "noteable_iid": 7}
    else:
        absent = GhTransport(executable="gh-not-installed")
        forge = GitHubForge(root=tmp_path, repository="o/r", transport=absent)
        comment = {"id": "IC_node"} if verb == "node" else {"databaseId": 9}
    if verb == "comment":
        assert forge.comment_on_issue(7, BODY) == (False, expected)
    else:
        assert forge.update_comment(comment, BODY) == (False, expected)


@pytest.mark.parametrize(
    ("answered", "expected"),
    [
        (({"id": 7}, ""), ("7", "")),
        (({}, ""), ("", "Forgejo did not return the new comment's id")),
        (([], ""), ("", "Forgejo did not return the new comment's id")),
    ],
)
def test_forgejo_names_the_comment_it_created(tmp_path, answered, expected):
    transport = RoutedTransport({"repos/o/r/issues/7/comments POST": answered})
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.create_issue_comment(7, BODY) == expected


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ({"out": '{"id": 12}'}, ("12", "")),
        ({"out": "{}"}, ("", "GitHub did not return the new comment's id")),
        ({"out": "[]"}, ("", "GitHub did not return the new comment's id")),
    ],
)
def test_github_names_the_comment_it_created(fake_gh, tmp_path, reply, expected):
    argv = ["api", "repos/o/r/issues/7/comments", "--method", "POST", "--raw-field", "body=@x"]
    fake_gh.script({" ".join(argv): reply})
    forge = GitHubForge(root=tmp_path, repository="o/r")
    assert forge.create_issue_comment(7, "@x") == expected


def test_github_reports_a_refused_or_unnameable_comment(fake_gh, monkeypatch, tmp_path):
    argv = "api repos/o/r/issues/7/comments --method POST --raw-field body=B"
    fake_gh.script({argv: {"err": "HTTP 403\n", "code": 1}})
    comment_id, problem = GitHubForge(root=tmp_path, repository="o/r").create_issue_comment(7, "B")
    assert comment_id == "" and "403" in problem
    monkeypatch.delenv("GH_REPO", raising=False)
    fake_gh.script({"repo view --json nameWithOwner": {"err": "no repo\n", "code": 1}})
    comment_id, problem = GitHubForge(root=tmp_path).create_issue_comment(7, "B")
    assert comment_id == "" and problem


@pytest.mark.parametrize("forge_type", [GitLabForge, BitbucketForge])
def test_a_forge_that_cannot_address_a_bare_number_refuses(tmp_path, forge_type):
    transport = RoutedTransport({})
    forge = forge_type(root=tmp_path, repository="o/r", transport=transport)
    comment_id, problem = forge.create_issue_comment(7, "B")
    assert comment_id == "" and problem
    assert transport.calls == []
