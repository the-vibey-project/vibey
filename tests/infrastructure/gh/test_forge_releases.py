# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge adapter reads and creates a tag and a release."""

from __future__ import annotations

import json

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.models.forge_release import ForgeRelease
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

F_404 = "Forgejo API error 404: not found"
G_404 = "GitLab API error 404: not found"
NOT_FORGEJO = (
    "forgejo does not support generate_notes: "
    "Forgejo has no release-notes generator; ask for a release without them"
)
NOT_GITLAB = (
    "gitlab does not support generate_notes: "
    "GitLab has no release-notes generator; ask for a release without them"
)
F_REFS = "repos/o/r/git/refs/tags/v1"
G_TAG = "projects/o%2Fr/repository/tags/v1"


def _forgejo(tmp_path, routes: dict) -> ForgejoForge:
    return ForgejoForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))


def _gitlab(tmp_path, routes: dict) -> GitLabForge:
    return GitLabForge(root=tmp_path, repository="o/r", transport=RoutedTransport(routes))


def test_forgejo_tag_and_release_routes(tmp_path):
    ref = {"ref": "refs/tags/v1", "object": {"sha": "abc"}}
    longer = {"ref": "refs/tags/v10", "object": {"sha": "zzz"}}
    release = {"tag_name": "v1", "name": "One", "draft": True}
    routes = {
        F_REFS: ([longer, "junk", ref], ""),
        "repos/o/r/git/refs/tags/v10": (longer, ""),
        "repos/o/r/git/refs/tags/v2": ([longer], ""),
        "repos/o/r/git/refs/tags/v3": ({"ref": "refs/tags/v3", "object": {}}, ""),
        "repos/o/r/git/refs/tags/gone": ([], F_404),
        "repos/o/r/git/refs/tags/down": ([], "Forgejo API error 500: boom"),
        "repos/o/r/tags POST": ({}, ""),
        "repos/o/r/releases/tags/v1": (release, ""),
        "repos/o/r/releases/tags/none": ([], F_404),
        "repos/o/r/releases/tags/odd": ([], ""),
        "repos/o/r/releases/tags/down": ([], "boom"),
        "repos/o/r/releases POST": ({}, ""),
    }
    forge = _forgejo(tmp_path, routes)
    assert forge.tag_target("v1") == ("abc", "")
    assert forge.tag_target("v10") == ("zzz", "")
    assert forge.tag_target("v2") == (None, "")  # a prefix match is not the tag
    assert forge.tag_target("v3") == (None, "")
    assert forge.tag_target("gone") == (None, "")
    assert forge.tag_target("down") == (None, "Forgejo API error 500: boom")

    assert forge.create_tag("v1", "abc") == (True, "")
    assert forge.release_by_tag("v1") == (ForgeRelease(tag="v1", name="One", draft=True), "")
    assert forge.release_by_tag("none") == (None, "")
    assert forge.release_by_tag("down") == (None, "boom")
    assert forge.release_by_tag("odd") == (
        None,
        "Forgejo answered repos/o/r/releases/tags/odd with something other than an object",
    )

    made = forge.create_release("v1", target="abc", title="One", generate_notes=False)
    assert made == (ForgeRelease(tag="v1", name="One"), "")
    refused = forge.create_release("v1", target="abc", title="One", generate_notes=True)
    assert refused == (None, NOT_FORGEJO)
    bodies = {args[0]: args[2] for args in forge.transport.calls if len(args) == 3}
    assert json.loads(bodies["repos/o/r/tags"]) == {"tag_name": "v1", "target": "abc"}
    sent = {
        "tag_name": "v1",
        "target_commitish": "abc",
        "name": "One",
        "body": "",
        "draft": False,
        "prerelease": False,
    }
    assert json.loads(bodies["repos/o/r/releases"]) == sent


def test_gitlab_tag_and_release_routes(tmp_path):
    routes = {
        G_TAG: ({"commit": {"id": "abc"}}, ""),
        "projects/o%2Fr/repository/tags/bare": ({}, ""),
        "projects/o%2Fr/repository/tags/gone": ([], G_404),
        "projects/o%2Fr/repository/tags/down": ([], "boom"),
        "projects/o%2Fr/repository/tags POST": ({}, ""),
        "projects/o%2Fr/releases/v1": ({"tag_name": "v1", "name": "One"}, ""),
        "projects/o%2Fr/releases/none": ([], G_404),
        "projects/o%2Fr/releases/down": ([], "boom"),
        "projects/o%2Fr/releases/odd": ([], ""),
        "projects/o%2Fr/releases POST": ({}, ""),
    }
    forge = _gitlab(tmp_path, routes)
    assert forge.tag_target("v1") == ("abc", "")
    assert forge.tag_target("bare") == (None, "")
    assert forge.tag_target("gone") == (None, "")
    assert forge.tag_target("down") == (None, "boom")
    assert forge.create_tag("v1", "abc") == (True, "")
    assert forge.release_by_tag("v1") == (ForgeRelease(tag="v1", name="One"), "")
    assert forge.release_by_tag("none") == (None, "")
    assert forge.release_by_tag("down") == (None, "boom")
    assert forge.release_by_tag("odd") == (
        None,
        "GitLab answered projects/o%2Fr/releases/odd with something other than an object",
    )
    made = forge.create_release("v1", target="abc", title="One", generate_notes=False)
    assert made == (ForgeRelease(tag="v1", name="One"), "")
    refused = forge.create_release("v1", target="abc", title="One", generate_notes=True)
    assert refused == (None, NOT_GITLAB)
    bodies = {args[0]: args[2] for args in forge.transport.calls if len(args) == 3}
    assert json.loads(bodies["projects/o%2Fr/repository/tags"]) == {
        "tag_name": "v1",
        "ref": "abc",
    }
    release = json.loads(bodies["projects/o%2Fr/releases"])
    assert release == {"tag_name": "v1", "ref": "abc", "name": "One"}


def test_github_tag_target_tells_absent_from_unreachable(fake_gh, tmp_path, monkeypatch):
    monkeypatch.setenv("GH_REPO", "o/r")
    forge = GitHubForge(root=tmp_path)
    ref = "api repos/o/r/git/ref/tags/v1"
    sha = json.dumps({"object": {"sha": "abc"}})
    unreadable = "`gh api` returned a tag reference that could not be read"
    cases = [
        ({"out": sha}, ("abc", "")),
        ({"err": "gh: Not Found (HTTP 404)\n", "code": 1}, (None, "")),
        (
            {"err": "gh: server error (HTTP 502)\n", "code": 1},
            (None, "gh: server error (HTTP 502)"),
        ),
        ({"err": "", "code": 1}, (None, "`gh api` exited 1")),
        ({"out": "not json"}, (None, unreadable)),
        ({"out": "[]"}, (None, unreadable)),
        ({"out": json.dumps({"object": {}})}, (None, unreadable)),
    ]
    for answer, expected in cases:
        fake_gh.script({ref: answer})
        assert forge.tag_target("v1") == expected
    assert fake_gh.invocations()[0]["cwd"] == str(tmp_path.resolve())


def test_github_create_tag_argv_and_failure_text(fake_gh, tmp_path, monkeypatch):
    monkeypatch.setenv("GH_REPO", "o/r")
    forge = GitHubForge(root=tmp_path)
    tag = "api repos/o/r/git/refs --method POST --field ref=refs/tags/v1 --field sha=abc"
    fake_gh.script({tag: {"out": "{}"}})
    assert forge.create_tag("v1", "abc") == (True, "")
    assert fake_gh.invocations() == [
        {"argv": tag.split(), "cwd": str(tmp_path.resolve()), "stdin": None}
    ]
    fake_gh.script({tag: {"err": "Reference already exists\n", "code": 1}})
    assert forge.create_tag("v1", "abc") == (False, "Reference already exists")
    fake_gh.script({tag: {"err": "", "code": 4}})
    assert forge.create_tag("v1", "abc") == (False, "`gh api` exited 4")


@pytest.mark.parametrize("bound", [True, False])
def test_github_release_view_and_create_argv(fake_gh, tmp_path, monkeypatch, bound):
    monkeypatch.setenv("GH_REPO", "o/r")
    forge = GitHubForge(root=tmp_path, repository="o/r" if bound else "")
    scope = ["--repo", "o/r"] if bound else []
    view = " ".join(["release", "view", "v1", *scope])
    fake_gh.script({view: {"out": "title: One\n"}})
    assert forge.release_by_tag("v1") == (ForgeRelease(tag="v1"), "")
    fake_gh.script({view: {"err": "release not found\n", "code": 1}})
    assert forge.release_by_tag("v1") == (None, "")
    fake_gh.script({view: {"err": "HTTP 502\n", "code": 1}})
    assert forge.release_by_tag("v1") == (None, "HTTP 502")

    for notes in (True, False):
        fake_gh.forget()
        head = ["release", "create", "v1", *scope, "--target", "abc", "--title", "One"]
        argv = head + (["--generate-notes"] if notes else [])
        fake_gh.script({" ".join(argv): {"out": "https://example/v1\n"}})
        made = forge.create_release("v1", target="abc", title="One", generate_notes=notes)
        assert made == (ForgeRelease(tag="v1", name="One"), "")
        cwd = str(tmp_path.resolve())
        assert fake_gh.invocations() == [{"argv": argv, "cwd": cwd, "stdin": None}]
    fake_gh.script({" ".join(argv): {"err": "denied\n", "code": 1}})
    assert forge.create_release("v1", target="abc", title="One", generate_notes=False)[1] == (
        "denied"
    )


def _verbs(forge):
    return {
        "tag_target": lambda: forge.tag_target("v1"),
        "create_tag": lambda: forge.create_tag("v1", "abc"),
        "release_by_tag": lambda: forge.release_by_tag("v1"),
        "create_release": lambda: forge.create_release(
            "v1", target="abc", title="One", generate_notes=False
        ),
    }


@pytest.mark.parametrize("verb", ["tag_target", "create_tag", "release_by_tag", "create_release"])
@pytest.mark.parametrize("kind", ["forgejo", "gitlab", "github"])
def test_every_release_verb_passes_a_problem_through(tmp_path, monkeypatch, verb, kind):
    if kind == "forgejo":
        forge = _forgejo(tmp_path, {})
    elif kind == "gitlab":
        forge = _gitlab(tmp_path, {})
    else:
        monkeypatch.delenv("GH_REPO", raising=False)
        absent = GhTransport(executable="gh-not-installed")
        forge = GitHubForge(root=tmp_path, repository="", transport=absent)
    value, problem = _verbs(forge)[verb]()
    assert value in (None, False) and problem


def test_github_tag_verbs_report_a_missing_client_after_the_repository_is_named(tmp_path):
    absent = GhTransport(executable="gh-not-installed")
    forge = GitHubForge(root=tmp_path, repository="o/r", transport=absent)
    missing = "the GitHub CLI (`gh-not-installed`) is not installed"
    assert forge.tag_target("v1") == (None, missing)
    assert forge.create_tag("v1", "abc") == (False, missing)


def test_forgejo_secret_names_page_through_the_listing(tmp_path):
    first = [{"name": "TOKEN"}, {"name": 7}, "junk", {"created": "x"}]
    routes = {
        "repos/o/r/actions/secrets?page=1&limit=50": (first, ""),
        "repos/o/r/actions/secrets?page=2&limit=50": ([{"name": "DEPLOY"}], ""),
        "repos/o/r/actions/secrets?page=3&limit=50": ([], ""),
    }
    forge = _forgejo(tmp_path, routes)
    assert forge.secret_names() == (frozenset({"TOKEN", "DEPLOY"}), "")


def test_forgejo_secret_names_pass_a_problem_through(tmp_path):
    forge = _forgejo(tmp_path, {"repos/o/r/actions/secrets?page=1&limit=50": ([], F_404)})
    assert forge.secret_names() == (frozenset(), F_404)


def test_gitlab_secret_names_are_the_variable_keys(tmp_path):
    items = [{"key": "TOKEN", "value": "never read"}, {"key": 3}, {"id": 1}]
    routes = {"projects/o%2Fr/variables?page=1&per_page=100": (items, "")}
    forge = _gitlab(tmp_path, routes)
    assert forge.secret_names() == (frozenset({"TOKEN"}), "")
    down = _gitlab(tmp_path, {"projects/o%2Fr/variables?page=1&per_page=100": ([], "boom")})
    assert down.secret_names() == (frozenset(), "boom")


def test_github_secret_names(fake_gh, tmp_path, monkeypatch):
    monkeypatch.delenv("GH_REPO", raising=False)
    cases = [
        (False, json.dumps([{"name": "TOKEN"}, {"name": 4}, {"other": 1}, "x"]), {"TOKEN"}),
        (True, json.dumps([]), set()),
    ]
    for bound, out, expected in cases:
        forge = GitHubForge(root=tmp_path, repository="o/r" if bound else "")
        scope = ["--repo", "o/r"] if bound else []
        argv = ["secret", "list", *scope, "--json", "name"]
        fake_gh.script({" ".join(argv): {"out": out}})
        assert forge.secret_names() == (frozenset(expected), "")
        assert fake_gh.invocations()[-1]["argv"] == argv
    unbound = GitHubForge(root=tmp_path)
    fake_gh.script({"secret list --json name": {"out": json.dumps({"name": "TOKEN"})}})
    assert unbound.secret_names() == (
        frozenset(),
        "`gh secret list` returned JSON that is not a list",
    )
    fake_gh.script({"secret list --json name": {"err": "no access\n", "code": 1}})
    assert unbound.secret_names() == (frozenset(), "gh secret list --json name: no access")


def test_github_secret_names_report_a_missing_client(tmp_path):
    absent = GhTransport(executable="gh-not-installed")
    forge = GitHubForge(root=tmp_path, repository="o/r", transport=absent)
    missing = "the GitHub CLI (`gh-not-installed`) is not installed"
    assert forge.secret_names() == (frozenset(), missing)
