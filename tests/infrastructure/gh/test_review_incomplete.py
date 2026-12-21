# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A degenerate reviewer answer is a retry, never a verdict.

Evidence: GitHub Actions run 50537472049 (PR review, "Exact-head code and documentation
review") reviewed PR #2058 at 1297d0662; the paid reviewer answered `pass=false`,
`complete=false`, summary "test", no findings, and the gate published it as a failed review
of the code. A verdict with no repair direction is not evidence about the change.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.infrastructure.gh.test_pr_automation import cfg, check, pr
from vibey.infrastructure.gh import pr_automation as pa
from vibey.infrastructure.gh.review_composition import FULL, REVIEW_COMPOSER
from vibey.infrastructure.gh.review_contract import REVIEW_CONTRACT

JUDGMENTS = REVIEW_CONTRACT.requires_wider_context
FINDING = {
    "severity": "major",
    "path": "README.md",
    "line": 3,
    "explanation": "the quick start names a flag that does not exist",
    "recommended_fix": "name the flag the CLI actually takes",
}


def _answer(**changes: Any) -> dict:
    return {
        "pass": True,
        **{name: True for name in JUDGMENTS},
        "summary": "Documentation keeps up with the change.",
        "findings": [],
    } | changes


def test_the_run_50537472049_answer_is_incomplete_not_a_failed_review():
    answer = _answer(**{"pass": False, "complete": False, "summary": "test"})
    envelope = REVIEW_COMPOSER.compose(answer, half=FULL, head_sha="abc")
    assert envelope["incomplete"]
    assert envelope["verdict"]["incomplete"] == envelope["incomplete"]
    assert envelope["repairable"] is False


@pytest.mark.parametrize("summary", ["", "   ", "test", "TODO", "n/a", "ok", "x"])
def test_a_placeholder_or_empty_summary_is_incomplete_even_when_everything_passes(summary):
    envelope = REVIEW_COMPOSER.compose(_answer(summary=summary), half=FULL, head_sha="abc")
    assert envelope["incomplete"]


def test_a_missing_summary_is_incomplete():
    answer = _answer()
    del answer["summary"]
    assert REVIEW_COMPOSER.compose(answer, half=FULL, head_sha="abc")["incomplete"]


def test_a_failure_with_no_findings_is_incomplete():
    answer = _answer(complete=False)
    assert REVIEW_COMPOSER.compose(answer, half=FULL, head_sha="abc")["incomplete"]


def test_a_failure_with_findings_is_a_real_review_and_stays_repairable():
    answer = _answer(complete=False, findings=[FINDING])
    envelope = REVIEW_COMPOSER.compose(answer, half=FULL, head_sha="abc")
    assert envelope["incomplete"] == ""
    assert envelope["repairable"] is True
    assert "incomplete" not in envelope["verdict"]


def test_a_real_passing_review_is_untouched():
    envelope = REVIEW_COMPOSER.compose(_answer(), half=FULL, head_sha="abc")
    assert envelope["incomplete"] == ""
    assert envelope["verdict"]["pass"] is True


def test_the_wider_half_is_held_to_the_same_standard():
    wider = {name: True for name in JUDGMENTS} | {
        "complete": False,
        "wider_summary": "test",
        "wider_findings": [],
    }
    local = {"pass": True, "summary": "Adds a flag.", "findings": []}
    local |= REVIEW_CONTRACT.placeholders()
    envelope = REVIEW_COMPOSER.compose(
        wider, half="requires-wider-context", sovereign=local, head_sha="abc"
    )
    assert envelope["incomplete"]


def test_a_wider_half_that_passes_with_a_real_summary_is_complete():
    wider = {name: True for name in JUDGMENTS} | {
        "wider_summary": "The documentation is current.",
        "wider_findings": [],
    }
    local = {"pass": True, "summary": "Adds a flag.", "findings": []}
    envelope = REVIEW_COMPOSER.compose(
        wider, half="requires-wider-context", sovereign=local, head_sha="abc"
    )
    assert envelope["incomplete"] == ""


# --- persistence and the bound ---------------------------------------------------------


def _incomplete_payload(head="abc"):
    return {"pass": False, "incomplete": "summary is a placeholder", "head_sha": head}


def test_an_incomplete_review_is_not_recorded_as_the_review_of_the_head():
    state = pa.updated_state(pr(), _incomplete_payload(), kind="review")
    assert state.review_sha is None and state.review_passed is None
    assert state.review_incomplete == 1 and state.review_incomplete_sha == "abc"
    assert state.history[-1]["incomplete"]


def test_incomplete_reviews_of_one_head_accumulate_and_reset_on_a_new_head():
    first = pa.updated_state(pr(), _incomplete_payload(), kind="review")
    again = pa.updated_state(
        pr(comments=[{"body": pa.state_body(first, "s")}]), _incomplete_payload(), kind="review"
    )
    assert again.review_incomplete == 2
    moved = pa.updated_state(
        pr(headRefOid="next", comments=[{"body": pa.state_body(again, "s")}]),
        _incomplete_payload("next"),
        kind="review",
    )
    assert moved.review_incomplete == 1


def test_a_real_review_clears_the_incomplete_count():
    spent = pa.AutomationState("abc", "abc", review_incomplete=1, review_incomplete_sha="abc")
    real = pa.updated_state(
        pr(comments=[{"body": pa.state_body(spent, "s")}]),
        {"pass": True, "head_sha": "abc"},
        kind="review",
    )
    assert real.review_incomplete == 0 and real.review_passed is True


def test_state_round_trips_the_incomplete_count():
    state = pa.AutomationState("abc", "abc", review_incomplete=2, review_incomplete_sha="abc")
    parsed = pa.parse_state([{"body": pa.state_body(state, "s")}])
    assert parsed.review_incomplete == 2 and parsed.review_incomplete_sha == "abc"


def test_the_head_is_reviewed_again_until_the_attempt_bound_then_blocked_as_incomplete(tmp_path):
    config = cfg(tmp_path, max_repair_attempts=2)
    green = pr(statusCheckRollup=[check()])
    one = pa.AutomationState("abc", "abc", review_incomplete=1, review_incomplete_sha="abc")
    assert pa.evaluate(green, config, expected_sha="abc", stored=one).state == "review"
    two = pa.AutomationState("abc", "abc", review_incomplete=2, review_incomplete_sha="abc")
    blocked = pa.evaluate(green, config, expected_sha="abc", stored=two)
    assert blocked.state == "blocked"
    assert "no usable verdict" in blocked.reason
    # A count from another head does not carry over.
    other = pa.AutomationState("abc", "abc", review_incomplete=2, review_incomplete_sha="old")
    assert pa.evaluate(green, config, expected_sha="abc", stored=other).state == "review"
