# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter's listings of open change requests by base, head pair and label."""

from __future__ import annotations

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

NUMBERS_ARGV = ["--base", "develop", "--state", "open", "--json", "number", "--jq"]
BETWEEN_ARGV = ["--base", "main", "--head", "develop", "--state", "open", "--json", "number"]


def _cwd(tmp_path):
    return str(tmp_path.resolve())


def test_github_numbers_listing_is_the_merge_trains_argv(fake_gh, tmp_path):
    key = "pr list --base develop --state open --json number --jq sort_by(.number)"
    fake_gh.script({key: {"out": '[{"number": 5}, "junk", {"number": "6"}, {"number": 3}]'}})
    forge = GitHubForge(root=tmp_path)
    assert forge.open_change_request_numbers(base="develop") == ((5, 3), "")
    argv = ["pr", "list", *NUMBERS_ARGV, "sort_by(.number)"]
    assert fake_gh.invocations() == [{"argv": argv, "cwd": _cwd(tmp_path), "stdin": None}]
    fake_gh.script({key: {"out": "null"}})
    assert forge.open_change_request_numbers(base="develop") == ((), "")
    fake_gh.script({key: {"out": "{}"}})
    not_list = "`gh pr list` returned JSON that is not a list"
    assert forge.open_change_request_numbers(base="develop") == ((), not_list)
    bound_key = "pr list --repo o/r --base develop --state open --json number --jq sort_by(.number)"
    fake_gh.script({bound_key: {"out": "[]"}})
    assert forge.for_repository("o/r").open_change_request_numbers(base="develop") == ((), "")
    bound = ["pr", "list", "--repo", "o/r", *NUMBERS_ARGV, "sort_by(.number)"]
    assert fake_gh.invocations()[-1]["argv"] == bound


def test_github_between_reads_the_jq_answer(fake_gh, tmp_path):
    key = 'pr list --base main --head develop --state open --json number --jq .[0].number // ""'
    fake_gh.script({key: {"out": "7\n"}})
    forge = GitHubForge(root=tmp_path)
    assert forge.open_change_request_between(base="main", head="develop") == (7, "")
    argv = ["pr", "list", *BETWEEN_ARGV, "--jq", '.[0].number // ""']
    assert fake_gh.invocations() == [{"argv": argv, "cwd": _cwd(tmp_path), "stdin": None}]
    fake_gh.script({key: {"out": "\n"}})
    assert forge.open_change_request_between(base="main", head="develop") == (None, "")
    fake_gh.script({key: {"err": "boom\n", "code": 1}})
    assert forge.open_change_request_between(base="main", head="develop") == (None, "boom")
    fake_gh.script({key: {"code": 1}})
    expected = (None, "`gh pr list` exited 1")
    assert forge.open_change_request_between(base="main", head="develop") == expected
    bound_key = 'pr list --repo o/r --base main --head develop --state open --json number --jq .[0].number // ""'
    fake_gh.script({bound_key: {"out": "4"}})
    bound_forge = forge.for_repository("o/r")
    assert bound_forge.open_change_request_between(base="main", head="develop") == (4, "")
    bound = ["pr", "list", "--repo", "o/r", *BETWEEN_ARGV, "--jq", '.[0].number // ""']
    assert fake_gh.invocations()[-1]["argv"] == bound


def test_github_labelled_listing_is_pr_automations_argv_when_bound(fake_gh, tmp_path):
    bound_key = "pr list --repo o/r --state open --label L --json number"
    fake_gh.script({bound_key: {"out": '[{"number": 2}]'}})
    bound = GitHubForge(root=tmp_path, repository="o/r")
    assert bound.labelled_open_change_request_numbers(label="L") == ((2,), "")
    argv = ["pr", "list", "--repo", "o/r", "--state", "open", "--label", "L", "--json", "number"]
    assert fake_gh.invocations() == [{"argv": argv, "cwd": _cwd(tmp_path), "stdin": None}]
    fake_gh.script({"pr list --state open --label L --json number": {"out": "[]"}})
    unbound = GitHubForge(root=tmp_path)
    assert unbound.labelled_open_change_request_numbers(label="L") == ((), "")
    plain = ["pr", "list", "--state", "open", "--label", "L", "--json", "number"]
    assert fake_gh.invocations()[-1]["argv"] == plain
    fake_gh.script({bound_key: {"err": "boom\n", "code": 1}})
    expected = ((), "gh pr list --repo o/r --state open --label L --json number: boom")
    assert bound.labelled_open_change_request_numbers(label="L") == expected


PULLS = [
    {
        "number": 9,
        "base": {"ref": "develop", "repo_id": 1},
        "head": {"ref": "topic", "repo_id": 1},
        "labels": [{"name": "L"}],
    },
    {
        "number": 4,
        "base": {"ref": "develop", "repo_id": 1},
        "head": {"ref": "fix", "repo_id": 1},
        "labels": [],
    },
    {
        "number": 7,
        "base": {"ref": "main", "repo_id": 1},
        "head": {"ref": "develop", "repo_id": 1},
        "labels": [{"name": "L"}],
    },
    {
        "number": 3,
        "base": {"ref": "main", "repo_id": 1},
        "head": {"ref": "develop", "repo_id": 2},
        "labels": [],
    },
    {
        "number": "x",
        "base": {"ref": "develop"},
        "head": {"ref": "develop"},
        "labels": [{"name": "L"}],
    },
]


def test_forgejo_listings_filter_one_paged_walk(tmp_path):
    routes = {
        "repos/o/r/pulls?state=open&page=1&limit=50": (PULLS, ""),
        "repos/o/r/pulls?state=open&page=2&limit=50": ([], ""),
    }
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.open_change_request_numbers(base="develop") == ((4, 9), "")
    assert forge.open_change_request_between(base="main", head="develop") == (7, "")
    assert forge.open_change_request_between(base="main", head="nope") == (None, "")
    assert forge.labelled_open_change_request_numbers(label="L") == ((7, 9), "")
    assert transport.calls[0] == ("repos/o/r/pulls?state=open&page=1&limit=50",)


def test_gitlab_listings_use_query_filters(tmp_path):
    base = "projects/o%2Fr/merge_requests?state=opened"
    page = "page=1&per_page=100"
    numbers = f"{base}&target_branch=release%2F1.0&{page}"
    between = f"{base}&target_branch=main&source_branch=develop&{page}"
    nothing = f"{base}&target_branch=main&source_branch=nope&{page}"
    labelled = f"{base}&labels=needs%20review&{page}"
    routes = {
        numbers: ([{"iid": 8}, {"iid": 2}, {"iid": "x"}], ""),
        between: (
            [
                {"iid": 6, "source_project_id": 1, "target_project_id": 1},
                {"iid": 5, "source_project_id": 2, "target_project_id": 1},
                {"iid": 9, "source_project_id": 1, "target_project_id": 1},
            ],
            "",
        ),
        nothing: ([], ""),
        labelled: ([{"iid": 4}, {"iid": 1}], ""),
    }
    transport = RoutedTransport(routes)
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.open_change_request_numbers(base="release/1.0") == ((2, 8), "")
    assert forge.open_change_request_between(base="main", head="develop") == (6, "")
    assert forge.open_change_request_between(base="main", head="nope") == (None, "")
    assert forge.labelled_open_change_request_numbers(label="needs review") == ((1, 4), "")
    assert [call[0] for call in transport.calls] == [numbers, between, nothing, labelled]


@pytest.mark.parametrize("kind", ["forgejo", "gitlab", "github"])
@pytest.mark.parametrize("verb", ["numbers", "between", "labelled"])
def test_every_listing_passes_a_problem_through(kind, verb, tmp_path):
    if kind == "github":
        absent = GhTransport(executable="gh-not-installed")
        forge = GitHubForge(root=tmp_path, transport=absent)
    elif kind == "forgejo":
        forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    else:
        forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    if verb == "numbers":
        value, problem = forge.open_change_request_numbers(base="develop")
    elif verb == "between":
        value, problem = forge.open_change_request_between(base="main", head="develop")
    else:
        value, problem = forge.labelled_open_change_request_numbers(label="L")
    assert value == (None if verb == "between" else ())
    if kind == "github":
        assert problem == "the GitHub CLI (`gh-not-installed`) is not installed"
    else:
        assert problem.startswith("no route for ")
