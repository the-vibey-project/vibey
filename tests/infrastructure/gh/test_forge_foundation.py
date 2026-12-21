# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge‑adapter foundation: `NotSupported`, and the seams of the two HTTP transports."""

from __future__ import annotations

import dataclasses
import subprocess
import urllib.request

import pytest

from tests.infrastructure.gh.forge_doubles import RecordingForge, RoutedTransport
from vibey.infrastructure.gh.config import GhConfig, PlatformConfig
from vibey.infrastructure.gh.forge import ForgeKind, ForgeRelease, NotSupported
from vibey.infrastructure.gh.forge_bitbucket import BitbucketForge
from vibey.infrastructure.gh.forge_forgejo import ForgejoForge
from vibey.infrastructure.gh.forge_github import GitHubForge
from vibey.infrastructure.gh.forge_gitlab import GitLabForge
from vibey.infrastructure.gh.forge_selector import ForgeSelector
from vibey.infrastructure.gh.forgejo_transport import ForgejoTransport
from vibey.infrastructure.gh.gh_transport import GhTransport
from vibey.infrastructure.gh.gitlab_transport import GitLabTransport
from vibey.infrastructure.gh.interfaces import (
    ForgejoTransportInterface,
    GitLabTransportInterface,
    NotSupportedInterface,
)
from vibey.infrastructure.gh.interfaces.forge_transport_interface import ForgeTransportInterface


class _HttpResponse:
    def __init__(self, payload: str) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self) -> bytes:
        return self.payload.encode()


def test_not_supported_names_the_forge_the_verb_and_the_reason():
    record = NotSupported(ForgeKind.GITLAB, "subject_facts", "numbers collide")
    assert record.problem == "gitlab does not support subject_facts: numbers collide"
    assert isinstance(record, NotSupportedInterface)
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.verb = "other"


@pytest.mark.parametrize(
    "transport_type,body",
    [
        (ForgejoTransport, ""),
        (ForgejoTransport, "  \n"),
        (GitLabTransport, ""),
        (GitLabTransport, "  \n"),
    ],
)
def test_transports_read_an_empty_success_as_an_empty_object(transport_type, body):
    def opener(request, timeout):
        return _HttpResponse(body)

    answer = dataclasses.replace(
        transport_type(opener=opener),
    ).survey(["repos/o/r/branches/x", "DELETE", ""])
    assert answer == ({}, "")


# The two tests the lane's own note recorded as "omitted for brevity to fit scope". Both are
# dictated by the spec down to their values, so nothing here is invented -- writing them is
# transcription, and leaving them out is what left GitLab's empty-body path uncovered.


@pytest.mark.parametrize("transport_type", [ForgejoTransport, GitLabTransport])
def test_transports_pass_their_timeout_to_the_opener(transport_type):
    seen: list[float] = []

    def opener(request, timeout):
        seen.append(timeout)
        return _HttpResponse("[]")

    assert transport_type(opener=opener).survey(["one"]) == ([], "")
    assert transport_type(timeout=5.0, opener=opener).survey(["one"]) == ([], "")
    assert seen == [30.0, 5.0]
    assert transport_type().timeout == 30.0


def test_transports_compare_equal_whatever_their_opener():
    def f(request, timeout):
        return _HttpResponse("[]")

    # `compare=False` on the field: two transports differing only in opener are the same
    # transport, so a selector's equality check is unaffected by how a test substitutes.
    assert ForgejoTransport(opener=f) == ForgejoTransport()
    assert GitLabTransport(opener=f) == GitLabTransport()
    # `repr=False`: the opener never shows up in a repr a person reads.
    assert "opener" not in repr(ForgejoTransport(opener=f))
    assert "opener" not in repr(GitLabTransport(opener=f))
    assert ForgejoTransport().opener is urllib.request.urlopen
    assert GitLabTransport().opener is urllib.request.urlopen
    assert isinstance(ForgejoTransport(), ForgejoTransportInterface)
    assert isinstance(GitLabTransport(), GitLabTransportInterface)


def test_every_name_the_interfaces_package_exports_can_be_imported():
    """`__all__` is a promise, and this branch briefly broke one.

    Adding `NotSupportedInterface` to the import block dropped `ProtectedRefInterface` from
    it while leaving the name in `__all__`, so `from vibey.infrastructure.gh.interfaces import
    ProtectedRefInterface` raised ImportError and `import *` broke with it. The tenant's
    2512 tests all passed: none of them imports that name from the package, which is exactly
    the gap `__all__` exists to cover and nothing was checking.
    """
    import vibey.infrastructure.gh.interfaces as package

    missing = [name for name in package.__all__ if not hasattr(package, name)]
    assert missing == [], f"__all__ promises names the package does not import: {missing}"


def test_a_not_supported_problem_is_told_apart_from_a_forge_that_could_not_be_asked():
    from vibey.infrastructure.gh.forge import ForgeKind, NotSupported

    for kind in ForgeKind:
        assert NotSupported.is_problem(NotSupported(kind, "releases", "none").problem)
    assert not NotSupported.is_problem("Bitbucket API error 401: Unauthorized")
    assert not NotSupported.is_problem("")


def test_routed_transport_answers_by_route_and_records_every_request():
    transport = RoutedTransport({"a": ([1], ""), "a DELETE": ({}, "")})
    assert isinstance(transport, ForgeTransportInterface)
    assert transport.survey(["a"]) == ([1], "")
    assert transport.survey(["a", "delete", ""]) == ({}, "")
    assert transport.survey(["b", "POST", "{}"]) == ([], "no route for b POST")
    assert transport.calls == [("a",), ("a", "delete", ""), ("b", "POST", "{}")]


def test_forgejo_pages_until_an_empty_page_and_reports_an_endless_listing(tmp_path):
    base = "repos/o/r/pulls?state=open"
    routes = {
        f"{base}&page=1&limit=2": ([{"n": 1}, "not-a-dict"], ""),
        f"{base}&page=2&limit=2": ([{"n": 2}], ""),
        f"{base}&page=3&limit=2": ([], ""),
    }
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport, page_size=2)
    assert forge._pages(base) == ([{"n": 1}, {"n": 2}], "")
    assert len(transport.calls) == 3
    pages = {f"{base}&page={n}&limit=2": ([{"n": n}], "") for n in (1, 2, 3)}
    endless = RoutedTransport(pages)
    capped = ForgejoForge(root=tmp_path, transport=endless, page_size=2, max_pages=3)
    expected = f"Forgejo listed more than 3 pages of {base}; the listing is incomplete"
    assert capped._pages(base) == ([], expected)


def test_gitlab_pages_until_a_short_page_and_reports_an_endless_listing(tmp_path):
    base = "projects/o%2Fr/merge_requests?state=opened"
    routes = {
        f"{base}&page=1&per_page=2": ([{"n": 1}, "not-a-dict"], ""),
        f"{base}&page=2&per_page=2": ([{"n": 2}], ""),
    }
    transport = RoutedTransport(routes)
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=transport, page_size=2)
    assert forge._pages(base) == ([{"n": 1}, {"n": 2}], "")
    assert len(transport.calls) == 2
    pages = {f"{base}&page={n}&per_page=1": ([{"n": n}], "") for n in (1, 2, 3)}
    endless = RoutedTransport(pages)
    capped = GitLabForge(root=tmp_path, transport=endless, page_size=1, max_pages=3)
    expected = f"GitLab listed more than 3 pages of {base}; the listing is incomplete"
    assert capped._pages(base) == ([], expected)


def test_pages_stop_once_they_hold_the_most_asked_for(tmp_path):
    three = [{"n": 1}, {"n": 2}, {"n": 3}]
    forgejo_transport = RoutedTransport({"repos/o/r/releases?page=1&limit=50": (three, "")})
    forgejo = ForgejoForge(root=tmp_path, repository="o/r", transport=forgejo_transport)
    assert forgejo._pages("repos/o/r/releases", most=2) == ([{"n": 1}, {"n": 2}], "")
    assert len(forgejo_transport.calls) == 1
    gitlab_routes = {"projects/o%2Fr/releases?page=1&per_page=100": (three, "")}
    gitlab_transport = RoutedTransport(gitlab_routes)
    gitlab = GitLabForge(root=tmp_path, repository="o/r", transport=gitlab_transport)
    assert gitlab._pages("projects/o%2Fr/releases", most=2) == ([{"n": 1}, {"n": 2}], "")
    assert len(gitlab_transport.calls) == 1


@pytest.mark.parametrize(
    ("forge_type", "name", "path", "query"),
    [
        (ForgejoForge, "Forgejo", "repos/o/r/releases", "page=1&limit=50"),
        (GitLabForge, "GitLab", "projects/o%2Fr/releases", "page=1&per_page=100"),
    ],
)
def test_pages_report_a_page_that_is_not_a_list_and_pass_a_problem_through(
    tmp_path, forge_type, name, path, query
):
    key = f"{path}?{query}"
    odd = forge_type(root=tmp_path, transport=RoutedTransport({key: ({}, "")}))
    expected = f"{name} answered {path} with something other than a list"
    assert odd._pages(path) == ([], expected)
    down = forge_type(root=tmp_path, transport=RoutedTransport({key: ([], "down")}))
    assert down._pages(path) == ([], "down")


def test_absent_recognises_only_the_404_sentence(tmp_path):
    forgejo = ForgejoForge(root=tmp_path)
    gitlab = GitLabForge(root=tmp_path)
    assert forgejo._absent("Forgejo API error 404: Not Found")
    assert not forgejo._absent("Forgejo API error 401: Unauthorized")
    assert not forgejo._absent("GitLab API error 404: Not Found")
    assert not forgejo._absent("")
    assert gitlab._absent("GitLab API error 404: Not Found")
    assert not gitlab._absent("GitLab API error 500: Internal Server Error")
    assert not gitlab._absent("Forgejo API error 404: Not Found")


def test_forgejo_heads_read_head_ref_and_releases_read_draft(tmp_path):
    pulls = [{"head": {"ref": "topic"}}, {"head": {"ref": None}}, {"head": {"ref": "other"}}]
    rows = [{"tag_name": "v2", "name": "Two", "draft": True}, {"tag_name": "v1", "name": "One"}]
    routes = {
        "repos/o/r/pulls?state=open&page=1&limit=50": (pulls, ""),
        "repos/o/r/pulls?state=open&page=2&limit=50": ([], ""),
        "repos/o/r/releases?page=1&limit=50": (rows, ""),
        "repos/o/r/releases?page=2&limit=50": ([], ""),
    }
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    assert forge.open_change_request_heads(limit=200) == (frozenset({"topic", "other"}), "")
    assert forge.open_change_request_heads(limit=1) == (frozenset({"topic"}), "")
    expected = (ForgeRelease("v2", "Two", True), ForgeRelease("v1", "One", False))
    assert forge.releases(limit=100) == (expected, "")


def test_gitlab_heads_and_releases_page_past_the_per_page_cap(tmp_path):
    heads = ([{"source_branch": "topic"}], "")
    rows = ([{"tag_name": "v1", "name": "One"}], "")
    routes = {
        "projects/o%2Fr/merge_requests?state=opened&page=1&per_page=100": heads,
        "projects/o%2Fr/releases?page=1&per_page=100": rows,
    }
    forge = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))
    assert forge.open_change_request_heads(limit=200) == (frozenset({"topic"}), "")
    assert forge.releases(limit=100) == ((ForgeRelease("v1", "One", False),), "")


def test_forgejo_reads_number_and_head_ref_and_only_the_issue_comments(tmp_path):
    pull = {
        "id": 901,
        "number": 7,
        "head": {"ref": "topic", "sha": "abc"},
        "base": {"ref": "develop"},
    }
    comments = [
        {"id": 1, "user": {"login": "ada", "username": "a"}, "body": "hi"},
        {"id": 2, "user": {"username": "bo"}, "body": "yo"},
    ]
    routes = {
        "repos/o/r/pulls/7": (pull, ""),
        "repos/o/r/issues/8": ({"id": 902, "number": 8, "title": "Bug"}, ""),
        "repos/o/r/issues/8/comments": (comments, ""),
    }
    transport = RoutedTransport(routes)
    forge = ForgejoForge(root=tmp_path, repository="o/r", transport=transport)
    change, _ = forge.get_change_request(7)
    assert change is not None and (change.number, change.head_ref) == (7, "topic")
    found, _ = forge.get_issue(8)
    assert found is not None and found.number == 8
    thread, problem = forge.get_issue_thread(8)
    assert [comment.author for comment in thread] == ["ada", "bo"] and problem == ""
    assert all("pulls/8/comments" not in call[0] for call in transport.calls)
    unrouted = "no route for repos/o/r/issues/9/comments"
    assert forge.get_issue_thread(9) == ((), unrouted)


def test_selector_hands_the_host_to_the_adapter(tmp_path):
    platform = PlatformConfig(kind="forgejo", host="git.example.org")
    forgejo = ForgeSelector._forgejo(GhConfig(root=tmp_path, platform=platform))
    assert forgejo.host == "git.example.org"
    assert forgejo.transport.host == "git.example.org"
    assert ForgeSelector._forgejo(GhConfig(root=tmp_path)).host == "forgejo.local"
    assert ForgeSelector._gitlab(GhConfig(root=tmp_path)).host == "gitlab.com"


def test_github_scope_is_empty_until_bound(tmp_path):
    forge = GitHubForge(root=tmp_path)
    unbound = ["pr", "view", "7", "--json", "x"]
    assert forge._scoped(["pr", "view", "7"], ["--json", "x"]) == unbound
    bound = ["pr", "view", "7", "--repo", "o/r", "--json", "x"]
    assert forge.for_repository("o/r")._scoped(["pr", "view", "7"], ["--json", "x"]) == bound


def test_github_repository_name_prefers_binding_then_gh_repo_then_gh(
    fake_gh, tmp_path, monkeypatch
):
    forge = GitHubForge(root=tmp_path)
    assert forge.for_repository("o/r").repository_name() == ("o/r", "")
    monkeypatch.setenv("GH_REPO", "a/b")
    assert forge.repository_name() == ("a/b", "")
    assert fake_gh.invocations() == []
    monkeypatch.setenv("GH_REPO", "")
    key = "repo view --json nameWithOwner"
    fake_gh.script({key: {"out": '{"nameWithOwner": "c/d"}'}})
    assert forge.repository_name() == ("c/d", "")
    argv = ["repo", "view", "--json", "nameWithOwner"]
    expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected
    fake_gh.script({key: {"err": "boom\n", "code": 1}})
    assert forge.repository_name() == ("", "gh repo view --json nameWithOwner: boom")
    unnamed = "`gh repo view` did not name the repository"
    fake_gh.script({key: {"out": "{}"}})
    assert forge.repository_name() == ("", unnamed)
    fake_gh.script({key: {"out": "[]"}})
    assert forge.repository_name() == ("", unnamed)
    absent = GhTransport(executable="gh-not-installed")
    missing = GitHubForge(root=tmp_path, transport=absent)
    not_installed = "the GitHub CLI (`gh-not-installed`) is not installed"
    assert missing.repository_name() == ("", not_installed)


def test_github_read_and_run_turn_every_failure_into_a_problem(fake_gh, tmp_path):
    fake_gh.script(
        {
            "pr view 7": {"out": '{"a": 1}'},
            "pr view 8": {"err": "nope\n", "code": 1},
            "pr view 9": {"out": "not json"},
        }
    )
    forge = GitHubForge(root=tmp_path)
    assert forge._read(["pr", "view", "7"]) == ({"a": 1}, "")
    assert forge._read(["pr", "view", "8"]) == (None, "gh pr view 8: nope")
    not_json = "`gh pr view` returned output that is not JSON"
    assert forge._read(["pr", "view", "9"]) == (None, not_json)
    run, problem = forge._run(["pr", "view", "8"])
    assert problem == "" and run is not None and run.returncode == 1
    absent = GhTransport(executable="gh-not-installed")
    missing = GitHubForge(root=tmp_path, transport=absent)
    not_installed = "the GitHub CLI (`gh-not-installed`) is not installed"
    assert missing._read(["pr", "view", "7"]) == (None, not_installed)
    assert missing._run(["pr", "view", "7"]) == (None, not_installed)


def test_github_failed_prefers_stderr_then_stdout_then_the_exit_code():
    both = subprocess.CompletedProcess(["gh"], 1, stdout="out\n", stderr="err\n")
    only_out = subprocess.CompletedProcess(["gh"], 2, stdout="out\n", stderr="")
    silent = subprocess.CompletedProcess(["gh"], 3, stdout=None, stderr=None)
    assert GitHubForge._failed(both, "gh api") == "err"
    assert GitHubForge._failed(only_out, "gh api") == "`gh api` exited 2"
    assert GitHubForge._failed(only_out, "gh api", with_stdout=True) == "out"
    assert GitHubForge._failed(silent, "gh api", with_stdout=True) == "`gh api` exited 3"


def test_github_delete_branch_runs_todays_argv(fake_gh, tmp_path, monkeypatch):
    monkeypatch.setenv("GH_REPO", "o/r")
    key = "api repos/o/r/git/refs/heads/fix/thing --method DELETE"
    fake_gh.script({key: {"out": ""}})
    forge = GitHubForge(root=tmp_path)
    assert forge.delete_branch("fix/thing") == (True, "")
    argv = ["api", "repos/o/r/git/refs/heads/fix/thing", "--method", "DELETE"]
    expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected
    fake_gh.script({key: {"err": "Reference does not exist\n", "code": 1}})
    assert forge.delete_branch("fix/thing") == (False, "Reference does not exist")
    fake_gh.script({key: {"out": '{"message": "Not Found"}\n', "code": 1}})
    assert forge.delete_branch("fix/thing") == (False, '{"message": "Not Found"}')
    monkeypatch.delenv("GH_REPO")
    unnamed = "gh repo view --json nameWithOwner: no scripted answer"
    assert forge.delete_branch("fix/thing") == (False, unnamed)
    absent = GhTransport(executable="gh-not-installed")
    missing = GitHubForge(root=tmp_path, repository="o/r", transport=absent)
    not_installed = "the GitHub CLI (`gh-not-installed`) is not installed"
    assert missing.delete_branch("fix/thing") == (False, not_installed)


def test_github_verbs_take_the_repository_from_repository_name(fake_gh, tmp_path, monkeypatch):
    monkeypatch.delenv("GH_REPO", raising=False)
    forge = GitHubForge(root=tmp_path)
    problem = "gh repo view --json nameWithOwner: no scripted answer"
    assert forge.list_artifacts("issue") == ([], problem)
    assert forge.get_reviews(7) == ((), problem)
    assert forge.get_check_results("abc") == ((), problem)
    assert forge.set_protected_ref("main", True) == (False, problem)
    assert forge.get_protected_refs() == (frozenset(), problem)
    monkeypatch.setenv("GH_REPO", "o/r")
    fake_gh.forget()
    fake_gh.script({"api repos/o/r/pulls/7/reviews": {"out": "[]"}})
    assert forge.get_reviews(7) == ((), "")
    argv = ["api", "repos/o/r/pulls/7/reviews"]
    expected = [{"argv": argv, "cwd": str(tmp_path.resolve()), "stdin": None}]
    assert fake_gh.invocations() == expected


def test_forgejo_and_gitlab_repository_name_and_delete_branch_routes(tmp_path):
    forgejo_transport = RoutedTransport({"repos/o/r/branches/fix/thing DELETE": ({}, "")})
    forgejo = ForgejoForge(root=tmp_path, repository="o/r", transport=forgejo_transport)
    assert forgejo.repository_name() == ("o/r", "")
    assert forgejo.delete_branch("fix/thing") == (True, "")
    assert forgejo_transport.calls == [("repos/o/r/branches/fix/thing", "DELETE", "")]
    gitlab_route = "projects/o%2Fr/repository/branches/fix%2Fthing DELETE"
    gitlab_transport = RoutedTransport({gitlab_route: ({}, "")})
    gitlab = GitLabForge(root=tmp_path, repository="o/r", transport=gitlab_transport)
    assert gitlab.repository_name() == ("o/r", "")
    assert gitlab.delete_branch("fix/thing") == (True, "")
    deleted = ("projects/o%2Fr/repository/branches/fix%2Fthing", "DELETE", "")
    assert gitlab_transport.calls == [deleted]
    refused = ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    assert refused.delete_branch("x") == (False, "no route for repos/o/r/branches/x DELETE")
    refused_gitlab = GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    gitlab_refusal = "no route for projects/o%2Fr/repository/branches/x DELETE"
    assert refused_gitlab.delete_branch("x") == (False, gitlab_refusal)
    remedy = "set [platform] repository, or give the clone an origin remote"
    forgejo_unnamed = f"no Forgejo repository is named: {remedy}"
    assert ForgejoForge(root=tmp_path).repository_name() == ("", forgejo_unnamed)
    gitlab_unnamed = f"no GitLab repository is named: {remedy}"
    assert GitLabForge(root=tmp_path).repository_name() == ("", gitlab_unnamed)


def test_bitbucket_repository_name_and_delete_branch_route(tmp_path):
    route = "repositories/o/r/refs/branches/fix/thing DELETE"
    transport = RoutedTransport({route: ({}, "")})
    forge = BitbucketForge(root=tmp_path, repository="o/r", transport=transport)
    assert forge.repository_name() == ("o/r", "")
    assert forge.delete_branch("fix/thing") == (True, "")
    assert transport.calls == [("repositories/o/r/refs/branches/fix/thing", "DELETE", "")]
    refused = BitbucketForge(root=tmp_path, repository="o/r", transport=RoutedTransport())
    expected = "no route for repositories/o/r/refs/branches/x DELETE"
    assert refused.delete_branch("x") == (False, expected)
    remedy = "set [platform] repository, or give the clone an origin remote"
    unnamed = f"no Bitbucket repository is named: {remedy}"
    assert BitbucketForge(root=tmp_path).repository_name() == ("", unnamed)


def test_recording_forge_answers_only_what_it_was_scripted():
    facts = {"number": 7}
    forge = RecordingForge(
        change_request_facts=(facts, ""),
        delete_branch=lambda branch: (branch == "topic", ""),
    )
    assert forge.repository_name() == ("o/r", "")
    assert forge.for_repository("a/b") is forge
    assert forge.change_request_facts(7) == (facts, "")
    assert forge.delete_branch("topic") == (True, "")
    assert forge.delete_branch(branch="other") == (False, "")
    expected = [
        ("repository_name",),
        ("for_repository", "a/b"),
        ("change_request_facts", 7),
        ("delete_branch", "topic"),
        ("delete_branch", ("branch", "other")),
    ]
    assert forge.calls == expected
    with pytest.raises(AttributeError):
        forge.get_issue(8)
    assert RecordingForge(repository_name=("x/y", "")).repository_name() == ("x/y", "")


def test_selector_binds_github_only_to_an_explicit_repository(tmp_path):
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    origin = "https://github.example/group/tool.git"
    subprocess.run(["git", "remote", "add", "origin", origin], cwd=repo, check=True)
    assert ForgeSelector._github(GhConfig(root=repo)).repository == ""
    assert ForgeSelector._forgejo(GhConfig(root=repo)).repository == "group/tool"
    platform = PlatformConfig(kind="github", repository="o/r")
    bound = ForgeSelector().select(GhConfig(root=repo, platform=platform))
    assert bound == GitHubForge(root=repo, repository="o/r", transport=GhTransport(host=None))


def test_selector_current_loads_the_configuration(tmp_path, monkeypatch):
    config = '[platform]\nkind = "gitlab"\nrepository = "group/tool"\n'
    (tmp_path / ".vibey-gh.toml").write_text(config, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    forge = ForgeSelector().current()
    assert isinstance(forge, GitLabForge)
    assert forge.repository == "group/tool"
    assert forge.root == tmp_path.resolve()


def test_resolve_prefers_injection_then_cfg(tmp_path, monkeypatch):
    injected = RecordingForge()
    selector = ForgeSelector()
    assert selector.resolve(injected) is injected
    assert selector.resolve(injected, GhConfig(root=tmp_path)) is injected
    assert injected.calls == []
    transport = ForgejoTransport(host="forgejo.local", token="")
    expected = ForgejoForge(root=tmp_path, transport=transport)
    assert selector.resolve(None, GhConfig(root=tmp_path)) == expected
    config = '[platform]\nkind = "gitlab"\n'
    (tmp_path / ".vibey-gh.toml").write_text(config, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert isinstance(selector.resolve(None), GitLabForge)
