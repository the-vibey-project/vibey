# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The durable state comment reaches the forge only through the adapter."""

from __future__ import annotations

import pytest

from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.infrastructure.gh.services.github_state import GithubState

MARKER = "vibey-gh-state-forge-test"
PATTERN = GithubState.marker_pattern(MARKER)
BODY = GithubState.render_body(MARKER, {"n": 1}, "State", "summary")
WRITES = {"comment_on_change_request", "comment_on_issue", "update_comment"}


def test_a_new_state_comment_goes_to_the_change_request_or_the_issue():
    on_pr = RecordingForge(comment_on_change_request=(True, ""))
    GithubState.upsert_comment(7, BODY, [], PATTERN, forge=on_pr)
    wanted = [("for_repository", "o/r"), ("comment_on_change_request", 7, BODY)]
    assert [call for call in on_pr.calls if call[0] != "repository_name"] == wanted

    on_issue = RecordingForge(comment_on_issue=(True, ""))
    GithubState.upsert_comment(7, BODY, [], PATTERN, subject="issue", forge=on_issue)
    wanted = [("for_repository", "o/r"), ("comment_on_issue", 7, BODY)]
    assert [call for call in on_issue.calls if call[0] != "repository_name"] == wanted


def test_an_existing_state_comment_is_updated_in_place():
    stored = {"body": BODY, "databaseId": 9}
    forge = RecordingForge(update_comment=(True, ""))
    comments = [{"body": "ordinary chatter"}, stored]
    GithubState.upsert_comment(7, BODY, comments, PATTERN, forge=forge)
    assert ("update_comment", stored, BODY) in forge.calls


def test_a_refused_write_raises_with_the_callers_prefix():
    forge = RecordingForge(update_comment=(False, "comment has no ID"))
    with pytest.raises(RuntimeError) as raised:
        GithubState.upsert_comment(7, BODY, [{"body": BODY}], PATTERN, forge=forge)
    assert str(raised.value) == "could not persist automation state: comment has no ID"


def test_a_repository_the_forge_cannot_name_is_an_error():
    forge = RecordingForge(repository_name=("", "no repository"))
    with pytest.raises(RuntimeError, match="no repository"):
        GithubState.upsert_comment(7, BODY, [], PATTERN, forge=forge)
    assert not any(call[0] in WRITES for call in forge.calls)
