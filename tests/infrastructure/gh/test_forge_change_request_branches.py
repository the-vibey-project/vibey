# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter's listing of open change-request branches and their fork flag."""

from __future__ import annotations

import dataclasses

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.forge import ChangeRequest
from vibey.infrastructure.gh.forge_forgejo import ForgejoForge
from vibey.infrastructure.gh.forge_forgejo_facts import ForgejoFacts
from vibey.infrastructure.gh.forge_github import GitHubForge
from vibey.infrastructure.gh.forge_gitlab import GitLabForge
from vibey.infrastructure.gh.forge_gitlab_facts import GitLabFacts
from vibey.infrastructure.gh.gh_transport import GhTransport
from vibey.infrastructure.gh.interfaces.class_contracts import ChangeRequestInterface
from vibey.infrastructure.gh.interfaces.forge_forgejo_facts_interface import ForgejoFactsInterface
from vibey.infrastructure.gh.interfaces.forge_gitlab_facts_interface import GitLabFactsInterface

FORK = {
    "number": 9,
    "title": "T",
    "body": None,
    "head": {"ref": "topic", "sha": "abc", "repo_id": 2},
    "base": {"ref": "develop", "repo_id": 1},
}
SAME = {
    "number": 4,
    "head": {"ref": "fix", "sha": "def", "repo_id": 1},
    "base": {"ref": "develop", "repo_id": 1},
}
MR_FORK = {
    "iid": 3,
    "source_branch": "topic",
    "sha": "abc",
    "target_branch": "main",
    "title": "T",
    "description": None,
    "source_project_id": 2,
    "target_project_id": 1,
}
MR_SAME = {
    "iid": 1,
    "source_branch": "fix",
    "sha": "def",
    "target_branch": "main",
    "source_project_id": 1,
    "target_project_id": 1,
}


def test_a_change_request_knows_whether_it_comes_from_a_fork():
    plain = ChangeRequest(number=1, head_ref="topic", head_sha="", base_ref="")
    assert plain.cross_repository is False
    forked = ChangeRequest(number=1, head_ref="t", head_sha="", base_ref="", cross_repository=True)
    assert forked.cross_repository is True
    assert isinstance(plain, ChangeRequestInterface)
    assert dataclasses.fields(ChangeRequest)[-1].name == "cross_repository"
    with pytest.raises(dataclasses.FrozenInstanceError):
        plain.cross_repository = False  # type: ignore[misc]


def test_forgejo_facts_read_a_branch_request():
    facts = ForgejoFacts()
    assert facts.branch_request(FORK) == ChangeRequest(
        9, "topic", "abc", "develop", "T", "", "OPEN", True
    )
    same_repo = {**FORK, "head": {"ref": "topic", "sha": "abc", "repo_id": 1}}
    assert facts.branch_request(same_repo).cross_repository is False
    assert facts.branch_request({"number": 4}) == ChangeRequest(
        4, "", "", "", "", "", "OPEN", False
    )
    assert isinstance(facts, ForgejoFactsInterface)


def test_gitlab_facts_read_a_branch_request():
    facts = GitLabFacts()
    assert facts.branch_request(MR_FORK) == ChangeRequest(
        3, "topic", "abc", "main", "T", "", "OPEN", True
    )
    same_project = {**MR_FORK, "source_project_id": 1}
    assert facts.branch_request(same_project).cross_repository is False
    assert isinstance(facts, GitLabFactsInterface)


def test_forgejo_branches_are_one_paged_walk_of_open_pulls(tmp_path):
    first = "repos/o/r/pulls?state=open&page=1&limit=50"
    routes = {
        first: ([FORK, SAME, {"number": "x"}], ""),
        "repos/o/r/pulls?state=open&page=2&limit=50": ([], ""),
    }
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    requests, problem = forge.open_change_request_branches(limit=100)
    assert problem == ""
    assert [(r.number, r.cross_repository) for r in requests] == [(9, True), (4, False)]
    assert transport.calls[0] == (first,)
    only, problem = forge.open_change_request_branches(limit=1)
    assert problem == "" and [r.number for r in only] == [9]


def test_gitlab_branches_are_one_paged_walk_of_open_merge_requests(tmp_path):
    route = "projects/o%2Fr/merge_requests?state=opened&page=1&per_page=100"
    transport = RoutedTransport({route: ([MR_FORK, MR_SAME, {"iid": "x"}], "")})
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    requests, problem = forge.open_change_request_branches(limit=100)
    assert problem == ""
    assert [(r.number, r.cross_repository) for r in requests] == [(3, True), (1, False)]
    assert transport.calls[0] == (route,)


def test_github_branches_listing_is_reconciles_argv_when_bound(fake_gh, tmp_path):
    answer = (
        '[{"number": 5, "headRefName": "topic", "isCrossRepository": false},'
        ' {"number": 6, "headRefName": null, "isCrossRepository": true}, {"number": "x"}, "junk"]'
    )
    tail = "--state open --limit 100 --json number,headRefName,isCrossRepository"
    fake_gh.script({f"pr list --repo o/r {tail}": {"out": answer}})
    bound = GitHubForge(root=tmp_path, repository="o/r")
    expected = (
        ChangeRequest(5, "topic", "", "", cross_repository=False),
        ChangeRequest(6, "", "", "", cross_repository=True),
    )
    assert bound.open_change_request_branches(limit=100) == (expected, "")
    argv = ["pr", "list", "--repo", "o/r", *tail.split()]
    assert fake_gh.invocations() == [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    fake_gh.script({f"pr list {tail}": {"out": "null"}})
    unbound = GitHubForge(root=tmp_path)
    assert unbound.open_change_request_branches(limit=100) == ((), "")
    assert fake_gh.invocations()[-1]["argv"] == ["pr", "list", *tail.split()]
    fake_gh.script({f"pr list {tail}": {"out": "{}"}})
    not_list = "`gh pr list` returned JSON that is not a list"
    assert unbound.open_change_request_branches(limit=100) == ((), not_list)


@pytest.mark.parametrize("kind", ["forgejo", "gitlab", "github"])
def test_every_branch_listing_passes_a_problem_through(kind, tmp_path):
    if kind == "github":
        absent = GhTransport(executable="gh-not-installed")
        forge = GitHubForge(root=tmp_path, transport=absent)
    elif kind == "forgejo":
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    else:
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    value, problem = forge.open_change_request_branches(limit=100)
    assert value == ()
    if kind == "github":
        assert problem == "the GitHub CLI (`gh-not-installed`) is not installed"
    else:
        assert problem.startswith("no route for ")
