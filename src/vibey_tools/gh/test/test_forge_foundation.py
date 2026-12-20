# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge‑adapter foundation: `NotSupported`, and the seams of the two HTTP transports."""

from __future__ import annotations

import dataclasses
import urllib.request

import pytest
from forge_doubles import RoutedTransport

from vibey_gh.config import GhConfig, PlatformConfig
from vibey_gh.forge import ForgeKind, ForgeRelease, NotSupported
from vibey_gh.forge_forgejo import ForgejoForge
from vibey_gh.forge_gitlab import GitLabForge
from vibey_gh.forge_selector import ForgeSelector
from vibey_gh.forgejo_transport import ForgejoTransport
from vibey_gh.gitlab_transport import GitLabTransport
from vibey_gh.interfaces import (
    ForgejoTransportInterface,
    GitLabTransportInterface,
    NotSupportedInterface,
)
from vibey_gh.interfaces.forge_transport_interface import ForgeTransportInterface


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
    it while leaving the name in `__all__`, so `from vibey_gh.interfaces import
    ProtectedRefInterface` raised ImportError and `import *` broke with it. The tenant's
    2512 tests all passed: none of them imports that name from the package, which is exactly
    the gap `__all__` exists to cover and nothing was checking.
    """
    import vibey_gh.interfaces as package

    missing = [name for name in package.__all__ if not hasattr(package, name)]
    assert missing == [], f"__all__ promises names the package does not import: {missing}"


def test_a_not_supported_problem_is_told_apart_from_a_forge_that_could_not_be_asked():
    from vibey_gh.forge import ForgeKind, NotSupported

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
