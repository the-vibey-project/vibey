# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import subprocess

import pytest

from vibey.domain.qwenloop.models.repo_item import RepoItem
from vibey.infrastructure.qwenloop.services.github import Github


class Result:
    def __init__(self, stdout: str) -> None:
        self.stdout = stdout


def _gh(_name: str) -> str:
    return "/usr/bin/gh"


def _answers(payload: str):  # type: ignore[no-untyped-def]
    return lambda *_args, **_kwargs: Result(payload)


def test_gh_missing_reports_unavailable() -> None:
    def missing(_name: str) -> None:
        return None

    assert Github.list_repo_names("owner", which=missing) is None
    assert Github.list_open_issues("owner", "repo", which=missing) is None
    assert Github.list_open_pull_requests("owner", "repo", which=missing) is None


def test_repo_list_success_and_filters_bad_entries() -> None:
    payload = '[{"name": "a"}, {"name": "b"}, {"nope": 1}, "not-a-dict"]'
    run = _answers(payload)
    assert Github.list_repo_names("owner", which=_gh, run=run) == ["a", "b"]


def test_repo_list_handles_non_list_payload() -> None:
    run = _answers("{}")
    assert Github.list_repo_names("owner", which=_gh, run=run) is None


@pytest.mark.parametrize(
    "failure",
    [
        subprocess.CalledProcessError(1, ["gh"]),
        subprocess.TimeoutExpired(["gh"], 30),
        OSError("no such file"),
        ValueError("bad json"),
    ],
)
def test_repo_list_reports_failures_as_none(failure: Exception) -> None:

    def fail(*_args, **_kwargs):  # type: ignore[no-untyped-def]
        raise failure

    run = fail
    assert Github.list_repo_names("owner", which=_gh, run=run) is None


def test_open_issues_and_pull_requests_parse_items() -> None:
    payload = (
        '[{"number": 1, "title": "fix it", "body": "details"}, '
        '{"number": 2, "title": "no body"}, '
        '{"title": "missing number"}]'
    )
    run = _answers(payload)
    issues = Github.list_open_issues("owner", "repo", which=_gh, run=run)
    assert issues == [
        RepoItem(number=1, title="fix it", body="details"),
        RepoItem(number=2, title="no body", body=""),
    ]
    prs = Github.list_open_pull_requests("owner", "repo", which=_gh, run=run)
    assert prs == issues


def test_open_issues_command_shape() -> None:
    captured: list[list[str]] = []

    def record(argv, **_kwargs):  # type: ignore[no-untyped-def]
        captured.append(list(argv))
        return Result("[]")

    run = record
    assert Github.list_open_issues("acme", "widgets", which=_gh, run=run) == []
    assert captured[0] == [
        "/usr/bin/gh",
        "issue",
        "list",
        "-R",
        "acme/widgets",
        "--state",
        "open",
        "--json",
        "number,title,body",
    ]
