# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter adds, removes and creates labels."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

DESCRIPTION = "Outside contribution awaiting the code owner"


def _bodies(transport):
    return [json.loads(call[2]) for call in transport.calls if len(call) > 2 and call[2]]


def test_forgejo_add_label_posts_the_name(tmp_path):
    routes = {"repos/o/r/issues/5/labels POST": ([{"id": 17, "name": "held"}], "")}
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.add_label(5, "held") == (True, "")
    assert _bodies(transport) == [{"labels": ["held"]}]


def test_forgejo_labels_are_looked_up_by_name(tmp_path):
    listing = [
        {"id": "x", "name": "held"},
        {"id": 17, "name": "held"},
        {"id": 18, "name": "other"},
    ]
    routes = {
        "repos/o/r/labels?page=1&limit=50": (listing, ""),
        "repos/o/r/labels?page=2&limit=50": ([], ""),
        "repos/o/r/issues/5/labels/17 DELETE": ({}, ""),
        "repos/o/r/labels/17 PATCH": ({}, ""),
        "repos/o/r/labels POST": ({}, ""),
    }
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.remove_label(5, "held") == (True, "")
    assert transport.calls[-1] == ("repos/o/r/issues/5/labels/17", "DELETE", "")
    transport.calls.clear()
    assert forge.remove_label(5, "missing") == (True, "")
    assert [call for call in transport.calls if len(call) > 1] == []
    transport.calls.clear()
    updated = forge.create_label(
        "held", colour="D93F0B", description="Outside", update_existing=True
    )
    assert updated == (True, "")
    assert transport.calls[-1][:2] == ("repos/o/r/labels/17", "PATCH")
    assert _bodies(transport) == [{"color": "#D93F0B", "description": "Outside"}]
    transport.calls.clear()
    exists = forge.create_label(
        "held", colour="D93F0B", description="Outside", update_existing=False
    )
    assert exists == (False, "label 'held' already exists")
    assert [call for call in transport.calls if len(call) > 1] == []
    transport.calls.clear()
    fresh = forge.create_label("fresh", colour="5319E7", description="New", update_existing=False)
    assert fresh == (True, "")
    assert transport.calls[-1][:2] == ("repos/o/r/labels", "POST")
    assert _bodies(transport) == [{"name": "fresh", "color": "#5319E7", "description": "New"}]


def test_gitlab_labels_route_and_retry_a_conflict_only_when_asked(tmp_path):
    mr = "projects/o%2Fr/merge_requests/5 PUT"
    create = "projects/o%2Fr/labels POST"
    edit = "projects/o%2Fr/labels/needs%20review PUT"
    transport = RoutedTransport({mr: ({}, ""), create: ({"id": 3}, ""), edit: ({}, "")})
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.add_label(5, "held") == (True, "")
    assert forge.remove_label(5, "held") == (True, "")
    made = forge.create_label(
        "needs review", colour="D93F0B", description="D", update_existing=False
    )
    assert made == (True, "")
    assert _bodies(transport) == [
        {"add_labels": "held"},
        {"remove_labels": "held"},
        {"name": "needs review", "color": "#D93F0B", "description": "D"},
    ]
    conflict = "GitLab API error 409: Conflict"
    transport = RoutedTransport({create: ([], conflict), edit: ({}, "")})
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    retried = forge.create_label(
        "needs review", colour="D93F0B", description="D", update_existing=True
    )
    assert retried == (True, "")
    assert transport.calls[-1][:2] == ("projects/o%2Fr/labels/needs%20review", "PUT")
    assert json.loads(transport.calls[-1][2]) == {"color": "#D93F0B", "description": "D"}
    transport = RoutedTransport({create: ([], conflict), edit: ({}, "")})
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    kept = forge.create_label(
        "needs review", colour="D93F0B", description="D", update_existing=False
    )
    assert kept == (False, conflict)
    assert len(transport.calls) == 1
    forbidden = "GitLab API error 403: Forbidden"
    transport = RoutedTransport({create: ([], forbidden), edit: ({}, "")})
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    denied = forge.create_label(
        "needs review", colour="D93F0B", description="D", update_existing=True
    )
    assert denied == (False, forbidden)
    assert len(transport.calls) == 1


@pytest.mark.parametrize("bound", [False, True])
def test_github_label_argvs_are_todays(fake_gh, tmp_path, bound):
    forge = GitHubForge(root=tmp_path, repository="o/r" if bound else "")
    scope = ["--repo", "o/r"] if bound else []
    cwd = str(tmp_path.resolve())
    created = ["label", "create", "held", *scope, "--color", "D93F0B", "--description", DESCRIPTION]
    cases = [
        (forge.add_label, (5, "L"), ["pr", "edit", "5", *scope, "--add-label", "L"], "gh pr edit"),
        (
            forge.remove_label,
            (5, "L"),
            ["pr", "edit", "5", *scope, "--remove-label", "L"],
            "gh pr edit",
        ),
    ]
    for verb, args, argv, label in cases:
        key = " ".join(argv)
        fake_gh.script({key: {"out": "ok"}})
        fake_gh.forget()
        assert verb(*args) == (True, "")
        assert fake_gh.invocations() == [{"argv": argv, "cwd": cwd, "stdin": None}]
        fake_gh.script({key: {"err": "denied\n", "code": 1}})
        assert verb(*args) == (False, "denied")
        fake_gh.script({key: {"code": 1}})
        assert verb(*args) == (False, f"`{label}` exited 1")
    for force in (False, True):
        argv = [*created, "--force"] if force else created
        key = " ".join(argv)
        fake_gh.script({key: {"out": "ok"}})
        fake_gh.forget()
        done = forge.create_label(
            "held", colour="D93F0B", description=DESCRIPTION, update_existing=force
        )
        assert done == (True, "")
        assert fake_gh.invocations() == [{"argv": argv, "cwd": cwd, "stdin": None}]
        fake_gh.script({key: {"err": "denied\n", "code": 1}})
        refused = forge.create_label(
            "held", colour="D93F0B", description=DESCRIPTION, update_existing=force
        )
        assert refused == (False, "denied")
        fake_gh.script({key: {"code": 1}})
        silent = forge.create_label(
            "held", colour="D93F0B", description=DESCRIPTION, update_existing=force
        )
        assert silent == (False, "`gh label create` exited 1")


@pytest.mark.parametrize("kind", ["forgejo", "gitlab", "github"])
@pytest.mark.parametrize("verb", ["add", "remove", "create"])
def test_every_label_verb_passes_a_problem_through(kind, verb, tmp_path):
    if kind == "github":
        absent = GhTransport(executable="gh-not-installed")
        forge = GitHubForge(root=tmp_path, transport=absent)
    elif kind == "forgejo":
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    else:
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    if verb == "add":
        done, problem = forge.add_label(5, "L")
    elif verb == "remove":
        done, problem = forge.remove_label(5, "L")
    else:
        done, problem = forge.create_label(
            "L", colour="D93F0B", description="D", update_existing=True
        )
    assert done is False
    if kind == "github":
        assert problem == "the GitHub CLI (`gh-not-installed`) is not installed"
    else:
        assert problem.startswith("no route for ")
