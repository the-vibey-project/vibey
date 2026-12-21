# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter creates, edits and merges change requests."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

CREATE = {"base": "develop", "head": "topic", "title": "T", "body": "B"}


def _bodies(transport):
    return [json.loads(call[2]) for call in transport.calls if len(call) > 2 and call[2]]


def test_forgejo_writes_route_and_send_json(tmp_path):
    routes = {
        "repos/o/r/pulls POST": ({"number": 12}, ""),
        "repos/o/r/pulls/5 PATCH": ({}, ""),
        "repos/o/r/pulls/5/merge POST": ({}, ""),
    }
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.create_change_request(**CREATE) == (12, "")
    assert forge.update_change_request(5, title="T", body="B") == (True, "")
    merged = forge.merge_change_request(5, method="squash", commit_body="C", bypass_rules=True)
    assert merged == (True, "")
    assert forge.merge_change_request(5, method="rebase") == (True, "")
    assert _bodies(transport) == [
        CREATE,
        {"title": "T", "body": "B"},
        {"Do": "squash", "force_merge": True, "MergeMessageField": "C"},
        {"Do": "rebase", "force_merge": False},
    ]
    unnumbered = RoutedTransport({"repos/o/r/pulls POST": ({}, "")})
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=unnumbered)
    answer = (None, "Forgejo opened a pull request but did not answer its number")
    assert forge.create_change_request(**CREATE) == answer
    fresh = RoutedTransport()
    refusing = ForgejoForge(root=tmp_path, repository="o/r", transport=fresh)
    refused = (False, "Forgejo cannot merge with method 'fast-forward'")
    assert refusing.merge_change_request(5, method="fast-forward") == refused
    assert fresh.calls == []


def test_gitlab_writes_route_and_refuse_what_gitlab_cannot_do(tmp_path):
    routes = {
        "projects/o%2Fr/merge_requests POST": ({"iid": 4}, ""),
        "projects/o%2Fr/merge_requests/5 PUT": ({}, ""),
        "projects/o%2Fr/merge_requests/5/merge PUT": ({}, ""),
    }
    transport = RoutedTransport(routes)
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.create_change_request(**CREATE) == (4, "")
    assert forge.update_change_request(5, title="T", body="B") == (True, "")
    assert forge.merge_change_request(5, method="squash", commit_body="C") == (True, "")
    assert forge.merge_change_request(5, method="merge", commit_body="C") == (True, "")
    assert forge.merge_change_request(5, method="squash") == (True, "")
    assert _bodies(transport) == [
        {"source_branch": "topic", "target_branch": "develop", "title": "T", "description": "B"},
        {"title": "T", "description": "B"},
        {"squash": True, "squash_commit_message": "C"},
        {"squash": False, "merge_commit_message": "C"},
        {"squash": True},
    ]
    unnumbered = RoutedTransport({"projects/o%2Fr/merge_requests POST": ({}, "")})
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=unnumbered)
    answer = (None, "GitLab opened a merge request but did not answer its number")
    assert forge.create_change_request(**CREATE) == answer
    fresh = RoutedTransport()
    refusing = GitLabForge(root=tmp_path, repository="o/r", transport=fresh)
    rebase = (
        "gitlab does not support merge_change_request(method='rebase'): "
        "GitLab sets the merge method per project, not per merge"
    )
    bypass = (
        "gitlab does not support merge_change_request(bypass_rules=True): "
        "GitLab has no per-merge override of approval rules"
    )
    unknown = "GitLab cannot merge with method 'fast-forward'"
    assert refusing.merge_change_request(5, method="rebase") == (False, rebase)
    assert refusing.merge_change_request(5, method="squash", bypass_rules=True) == (False, bypass)
    assert refusing.merge_change_request(5, method="fast-forward") == (False, unknown)
    assert fresh.calls == []


def test_github_create_reads_the_number_from_the_url(fake_gh, tmp_path):
    tail = ["--base", "develop", "--head", "topic", "--title", "T", "--body", "B"]
    fake_gh.script({" ".join(["pr", "create", *tail]): {"out": "https://github.com/o/r/pull/12\n"}})
    forge = GitHubForge(root=tmp_path)
    assert forge.create_change_request(**CREATE) == (12, "")
    argv = ["pr", "create", *tail]
    assert fake_gh.invocations() == [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    bound_key = " ".join(["pr", "create", "--repo", "o/r", *tail])
    fake_gh.script({bound_key: {"out": "\n"}})
    bound = GitHubForge(root=tmp_path, repository="o/r")
    unnumbered = (None, "`gh pr create` printed no pull request number")
    assert bound.create_change_request(**CREATE) == unnumbered
    assert fake_gh.invocations()[-1]["argv"] == ["pr", "create", "--repo", "o/r", *tail]
    fake_gh.script({bound_key: {"err": "boom\n", "code": 1}})
    assert bound.create_change_request(**CREATE) == (None, "boom")


def test_github_update_falls_back_to_rest_only_for_projects_classic(fake_gh, tmp_path):
    edit = ["pr", "edit", "5", "--title", "T", "--body", "B"]
    rest = [
        "api",
        "repos/{owner}/{repo}/pulls/5",
        "--method",
        "PATCH",
        "-f",
        "title=T",
        "-f",
        "body=B",
    ]
    forge = GitHubForge(root=tmp_path)
    cwd = str(tmp_path.resolve())

    def run(edit_answer, rest_answer=None):
        script = {" ".join(edit): edit_answer}
        if rest_answer is not None:
            script[" ".join(rest)] = rest_answer
        fake_gh.script(script)
        fake_gh.forget()
        return forge.update_change_request(5, title="T", body="B")

    assert run({"out": "ok"}) == (True, "")
    assert fake_gh.invocations() == [{"argv": edit, "cwd": cwd, "stdin": None}]
    plain = run({"err": "  HTTP 403:\n  Resource not accessible  ", "code": 1})
    assert plain == (False, "HTTP 403: Resource not accessible")
    assert len(fake_gh.invocations()) == 1
    assert run({"code": 1}) == (False, "gh pr edit exited 1")
    classic = (
        "GraphQL: Projects (classic) is being deprecated (repository.pullRequest.projectCards)"
    )
    assert run({"err": classic, "code": 1}, {"out": "ok"}) == (True, "")
    assert [call["argv"] for call in fake_gh.invocations()] == [edit, rest]
    both = run(
        {"err": "projectCards is gone", "code": 1}, {"err": "HTTP 404: Not Found", "code": 1}
    )
    expected = "projectCards is gone; the REST fallback failed too \u2014 HTTP 404: Not Found"
    assert both == (False, expected)
    bound_edit = ["pr", "edit", "5", "--repo", "o/r", "--title", "T", "--body", "B"]
    fake_gh.script(
        {" ".join(bound_edit): {"err": classic, "code": 1}, " ".join(rest): {"out": "ok"}}
    )
    fake_gh.forget()
    bound = GitHubForge(root=tmp_path, repository="o/r")
    assert bound.update_change_request(5, title="T", body="B") == (True, "")
    assert [call["argv"] for call in fake_gh.invocations()] == [bound_edit, rest]


def test_github_rest_fallback_reports_a_missing_gh(fake_gh, tmp_path):
    classic = "projectCards"
    fake_gh.script({"pr edit 5 --title T --body B": {"err": classic, "code": 1}})
    absent = GhTransport(executable="gh-not-installed")
    assert GitHubForge(root=tmp_path, transport=absent).update_change_request(
        5, title="T", body="B"
    ) == (False, "the GitHub CLI (`gh-not-installed`) is not installed")


def test_github_merge_argv_orders_method_body_admin(fake_gh, tmp_path):
    full = ["pr", "merge", "5", "--squash", "--body", "B", "--admin"]
    fake_gh.script({" ".join(full): {"out": "merged"}})
    forge = GitHubForge(root=tmp_path)
    merged = forge.merge_change_request(5, method="squash", commit_body="B", bypass_rules=True)
    assert merged == (True, "")
    assert fake_gh.invocations() == [{"argv": full, "cwd": str(tmp_path.resolve()), "stdin": None}]
    bound_argv = ["pr", "merge", "5", "--repo", "o/r", "--squash", "--body", "B", "--admin"]
    fake_gh.script({" ".join(bound_argv): {"out": "merged"}})
    bound = GitHubForge(root=tmp_path, repository="o/r")
    assert bound.merge_change_request(5, method="squash", commit_body="B", bypass_rules=True)[0]
    assert fake_gh.invocations()[-1]["argv"] == bound_argv
    fake_gh.script({"pr merge 5 --rebase": {"out": "merged"}})
    assert forge.merge_change_request(5, method="rebase") == (True, "")
    assert fake_gh.invocations()[-1]["argv"] == ["pr", "merge", "5", "--rebase"]
    fake_gh.script({"pr merge 5 --rebase": {"err": "denied\n", "code": 1}})
    assert forge.merge_change_request(5, method="rebase") == (False, "denied")
    fake_gh.script({"pr merge 5 --rebase": {"out": "not mergeable", "code": 1}})
    assert forge.merge_change_request(5, method="rebase") == (False, "not mergeable")
    fake_gh.script({"pr merge 5 --rebase": {"code": 1}})
    assert forge.merge_change_request(5, method="rebase") == (False, "`gh pr merge` exited 1")


@pytest.mark.parametrize("kind", ["forgejo", "gitlab", "github"])
@pytest.mark.parametrize("verb", ["create", "update", "merge"])
def test_every_write_passes_a_transport_problem_through(kind, verb, tmp_path):
    if kind == "github":
        absent = GhTransport(executable="gh-not-installed")
        forge = GitHubForge(root=tmp_path, transport=absent)
    elif kind == "forgejo":
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    else:
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    if verb == "create":
        value, problem = forge.create_change_request(**CREATE)
        assert value is None
    elif verb == "update":
        value, problem = forge.update_change_request(5, title="T", body="B")
        assert value is False
    else:
        value, problem = forge.merge_change_request(5, method="squash")
        assert value is False
    if kind == "github":
        assert problem == "the GitHub CLI (`gh-not-installed`) is not installed"
    else:
        assert problem.startswith("no route for ")
