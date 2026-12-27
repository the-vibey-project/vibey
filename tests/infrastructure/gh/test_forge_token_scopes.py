# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`token_scopes`: which scopes the calling token holds, through each forge adapter (#783)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.infrastructure.gh.forge_doubles import RoutedTransport
from vibey.infrastructure.gh.services.bitbucket_forge import BitbucketForge
from vibey.infrastructure.gh.services.forgejo_forge import ForgejoForge
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.git_lab_forge import GitLabForge

HEADERS = "HTTP/2.0 200 OK\nContent-Type: application/json\n"
SCOPES = "X-Oauth-Scopes: repo, workflow, read:org\nX-Accepted-Oauth-Scopes: \n"
BODY = '\n{"login": "octo"}'


def test_github_reads_the_scopes_header(fake_gh, tmp_path):
    fake_gh.script({"api user --include": {"out": HEADERS + SCOPES + BODY}})
    scopes = GitHubForge(root=tmp_path).token_scopes()
    assert scopes == (frozenset({"repo", "workflow", "read:org"}), "")
    assert fake_gh.invocations() == [
        {"argv": ["api", "user", "--include"], "cwd": str(tmp_path.resolve()), "stdin": None}
    ]


@pytest.mark.parametrize(
    ("answer", "scopes"),
    [
        (HEADERS + BODY, None),
        (HEADERS + "\nX-Oauth-Scopes: fake\n", None),
        (HEADERS, None),
        ("X-Oauth-Scopes: \n\n{}", frozenset()),
    ],
)
def test_github_a_token_without_a_scope_list_says_so(answer, scopes, fake_gh, tmp_path):
    fake_gh.script({"api user --include": {"out": answer}})
    assert GitHubForge(root=tmp_path).token_scopes() == (scopes, "")


def test_github_failures_are_problems(fake_gh, tmp_path, monkeypatch):
    fake_gh.script({"api user --include": {"code": 1, "err": "HTTP 401: Bad credentials"}})
    forge = GitHubForge(root=tmp_path)
    assert forge.token_scopes() == (None, "HTTP 401: Bad credentials")
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    scopes, problem = forge.token_scopes()
    assert scopes is None and "is not installed" in problem


@pytest.mark.parametrize(
    ("adapter", "problem"),
    [
        (
            ForgejoForge,
            "forgejo does not support token_scopes: Forgejo does not report the scopes of the"
            " token a call is made with",
        ),
        (
            BitbucketForge,
            "bitbucket does not support token_scopes: vibey-gh reads no scope list from a"
            " Bitbucket token",
        ),
    ],
)
def test_a_forge_that_cannot_say_answers_not_supported(adapter, problem, tmp_path):
    assert adapter(root=tmp_path).token_scopes() == (None, problem)


def gitlab(tmp_path: Path, answer: tuple[object, str]) -> GitLabForge:
    routed = RoutedTransport({"personal_access_tokens/self": answer})
    return GitLabForge(root=tmp_path, repository="o/r", transport=routed)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (
            ({"scopes": ["api", "read_repository"]}, ""),
            (frozenset({"api", "read_repository"}), ""),
        ),
        (({"name": "t"}, ""), (None, "GitLab answered no scope list for this token")),
        (([], "GitLab API error 401: Unauthorized"), (None, "GitLab API error 401: Unauthorized")),
    ],
)
def test_gitlab_reads_its_token(answer, expected, tmp_path):
    assert gitlab(tmp_path, answer).token_scopes() == expected
