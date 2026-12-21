# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether a repeat test request reuses a recorded run, runs, or is parked (sub-doctrine 8.e,
ADR-0045 section 7, issue #445).

The modules are imported whole, never by name: their classes begin with `Test`, and pytest would try
to collect one imported into this namespace.
"""

import dataclasses
from datetime import UTC, datetime, timedelta

import pytest

from vibey.domain.engine.models.recorded_attempt import RecordedAttempt
from vibey.domain.engine.models.reuse_decision import ReuseDecision
from vibey.domain.engine.models.reuse_verdict import ReuseVerdict
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.services.interfaces.test_reuse_policy_interface import (
    TestReusePolicyInterface,
)
from vibey.domain.engine.services.test_reuse_policy import TestReusePolicy

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
POLICY = TestReusePolicy(pass_ttl=timedelta(hours=24), fail_ttl=timedelta(minutes=10))


def _attempt(
    run_id: str,
    attempt: int,
    outcome: TestOutcome | None,
    *,
    age: timedelta = timedelta(minutes=1),
    reusable: bool = True,
    answered: bool = False,
) -> RecordedAttempt:
    return RecordedAttempt(
        run_id=run_id,
        attempt=attempt,
        outcome=outcome,
        recorded_at=None if outcome is None else NOW - age,
        reusable=reusable,
        answered=answered,
    )


def _decide(
    attempts: list[RecordedAttempt], *, fresh: bool = False, grant: bool = False
) -> ReuseDecision:
    return POLICY.decide(attempts, now=NOW, fresh=fresh, grant=grant)


def _crashed(**change: object) -> RecordedAttempt:
    return dataclasses.replace(_attempt("r1", 1, TestOutcome.CRASHED), **change)


def test_unanswered_dead_letter_parks_the_key() -> None:
    for outcome in (TestOutcome.CRASHED, TestOutcome.TIMED_OUT, TestOutcome.UNEXECUTABLE):
        latest = _attempt("r9", 1, outcome)
        decision = _decide([latest])
        assert decision.verdict is ReuseVerdict.PARKED
        assert decision.attempt == latest
        assert (decision.flaky, decision.flaky_runs) == (False, ())
        assert decision.reason == (
            f"run r9 ended {outcome.value}; requeue it with `vibey test requeue r9`"
        )


def test_answered_dead_letter_does_not_park() -> None:
    decision = _decide([_attempt("r1", 1, TestOutcome.CRASHED, answered=True)])
    assert decision.verdict is ReuseVerdict.EXECUTE
    assert decision.reason == "the latest recorded run of this input is not reusable"


def test_grant_runs_a_parked_key() -> None:
    decision = _decide([_crashed()], grant=True)
    assert decision == ReuseDecision(
        ReuseVerdict.EXECUTE, None, False, (), "a requeue granted a new run"
    )


def test_fresh_does_not_run_a_parked_key() -> None:
    assert _decide([_crashed()], fresh=True).verdict is ReuseVerdict.PARKED
    assert _decide([_crashed()], fresh=True, grant=True).reason == "a requeue granted a new run"


def test_fresh_executes_otherwise() -> None:
    reusable = [_attempt("r1", 1, TestOutcome.PASSED)]
    decision = _decide(reusable, fresh=True)
    assert decision == ReuseDecision(
        ReuseVerdict.EXECUTE, None, False, (), "a fresh run was requested"
    )
    assert _decide(reusable).verdict is ReuseVerdict.REUSE


def test_grant_without_a_record_still_executes() -> None:
    assert _decide([], grant=True).reason == "a requeue granted a new run"


def test_pass_and_fail_mark_the_key_flaky() -> None:
    attempts = [
        _attempt("p1", 1, TestOutcome.PASSED),
        _attempt("f1", 2, TestOutcome.FAILED),
        _attempt("p2", 3, TestOutcome.PASSED),
        _attempt("f2", 4, TestOutcome.FAILED),
    ]
    decision = _decide(attempts)
    assert decision.verdict is ReuseVerdict.EXECUTE
    assert decision.flaky is True
    assert decision.flaky_runs == ("p2", "f2")
    assert decision.attempt is None
    assert decision.reason == (
        "this input has both passed (run p2) and failed (run f2); "
        "the evidence is contradictory, so it runs again"
    )


def test_flaky_outranks_a_still_valid_result_and_is_outranked_by_parking() -> None:
    mixed = [_attempt("p1", 1, TestOutcome.PASSED), _attempt("f1", 2, TestOutcome.FAILED)]
    assert _decide(mixed).flaky is True
    parked = [*mixed, _attempt("c1", 3, TestOutcome.CRASHED)]
    assert _decide(parked).verdict is ReuseVerdict.PARKED
    assert _decide(parked, grant=True).flaky is False
    assert _decide(mixed, fresh=True).flaky is False


def test_unreusable_runs_are_no_flaky_evidence() -> None:
    attempts = [
        _attempt("p1", 1, TestOutcome.PASSED, reusable=False),
        _attempt("f1", 2, TestOutcome.FAILED),
    ]
    decision = _decide(attempts)
    assert decision.flaky is False
    assert decision.verdict is ReuseVerdict.REUSE


def test_no_record_executes() -> None:
    assert _decide([]) == ReuseDecision(
        ReuseVerdict.EXECUTE, None, False, (), "no recorded result for this input"
    )


def test_unreusable_latest_executes() -> None:
    expected = "the latest recorded run of this input is not reusable"
    assert _decide([_attempt("r1", 1, TestOutcome.PASSED, reusable=False)]).reason == expected
    assert _decide([_attempt("r1", 1, TestOutcome.ABANDONED)]).reason == expected


def test_pass_inside_its_window_is_reused() -> None:
    latest = _attempt("r1", 1, TestOutcome.PASSED, age=timedelta(hours=23))
    decision = _decide([latest])
    assert decision.verdict is ReuseVerdict.REUSE
    assert decision.attempt == latest
    assert (decision.flaky, decision.flaky_runs) == (False, ())
    assert decision.reason == f"reusing run r1, recorded {latest.recorded_at.isoformat()}"  # type: ignore[union-attr]


def test_fail_inside_its_shorter_window_is_reused() -> None:
    latest = _attempt("r1", 1, TestOutcome.FAILED, age=timedelta(minutes=9))
    assert _decide([latest]).verdict is ReuseVerdict.REUSE
    # A result as old as a pass window would allow has expired for a failure.
    old = _attempt("r2", 1, TestOutcome.FAILED, age=timedelta(minutes=30))
    assert _decide([old]).verdict is ReuseVerdict.EXECUTE


def test_the_window_is_inclusive() -> None:
    edge = _attempt("r1", 1, TestOutcome.PASSED, age=timedelta(hours=24))
    assert _decide([edge]).verdict is ReuseVerdict.REUSE
    past = _attempt("r1", 1, TestOutcome.PASSED, age=timedelta(hours=24, seconds=1))
    assert _decide([past]).verdict is ReuseVerdict.EXECUTE


@pytest.mark.parametrize(
    ("outcome", "age"),
    [
        (TestOutcome.PASSED, timedelta(hours=25)),
        (TestOutcome.FAILED, timedelta(minutes=11)),
    ],
)
def test_expired_results_execute(outcome: TestOutcome, age: timedelta) -> None:
    latest = _attempt("r1", 1, outcome, age=age)
    decision = _decide([latest])
    assert decision.verdict is ReuseVerdict.EXECUTE
    assert decision.attempt is None
    assert decision.reason == (
        f"the recorded result from {latest.recorded_at.isoformat()} has expired"  # type: ignore[union-attr]
    )


def test_a_zero_ttl_reuses_only_an_instant_result() -> None:
    zero = TestReusePolicy(pass_ttl=timedelta(0), fail_ttl=timedelta(0))
    instant = _attempt("r1", 1, TestOutcome.PASSED, age=timedelta(0))
    assert zero.decide([instant], now=NOW, fresh=False, grant=False).verdict is ReuseVerdict.REUSE


def test_running_attempts_are_ignored() -> None:
    passed = _attempt("r1", 1, TestOutcome.PASSED)
    running = _attempt("r2", 2, None)
    assert _decide([passed, running]).attempt == passed
    assert _decide([running]).reason == "no recorded result for this input"
    # A running attempt after a dead letter does not unpark it, and one before it changes nothing.
    assert _decide([_crashed(), _attempt("r2", 2, None)]).verdict is ReuseVerdict.PARKED


def test_attempts_are_sorted_by_number() -> None:
    first = _attempt("f1", 1, TestOutcome.FAILED)
    second = _attempt("p2", 2, TestOutcome.PASSED)
    forward = _decide([first, second])
    backward = _decide([second, first])
    assert forward == backward
    assert forward.flaky_runs == ("p2", "f1")
    crashed_last = [_attempt("c3", 3, TestOutcome.CRASHED), first, second]
    assert _decide(crashed_last).verdict is ReuseVerdict.PARKED
    passed_last = [
        _attempt("p3", 3, TestOutcome.PASSED),
        _attempt("c2", 2, TestOutcome.CRASHED),
    ]
    assert _decide(passed_last).attempt == passed_last[0]


def test_naive_now_and_negative_ttl_are_rejected() -> None:
    with pytest.raises(ValueError, match="now must be timezone-aware"):
        POLICY.decide([], now=datetime(2026, 12, 20, 12, 0), fresh=False, grant=False)
    with pytest.raises(ValueError, match="ttl"):
        TestReusePolicy(pass_ttl=timedelta(seconds=-1), fail_ttl=timedelta(0))
    with pytest.raises(ValueError, match="ttl"):
        TestReusePolicy(pass_ttl=timedelta(0), fail_ttl=timedelta(seconds=-1))


@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"attempt": 0}, "attempt"),
        ({"recorded_at": None}, "recorded_at is required"),
        ({"recorded_at": datetime(2026, 12, 20, 12, 0)}, "timezone-aware"),
    ],
)
def test_recorded_attempt_invariants(change: dict[str, object], match: str) -> None:
    fields: dict[str, object] = {
        "run_id": "r1",
        "attempt": 1,
        "outcome": TestOutcome.PASSED,
        "recorded_at": NOW,
        "reusable": True,
    }
    with pytest.raises(ValueError, match=match):
        RecordedAttempt(**{**fields, **change})  # type: ignore[arg-type]


def test_a_running_attempt_needs_no_timestamp() -> None:
    running = RecordedAttempt("r1", 1, None, None, False)
    assert running.answered is False


def test_policy_satisfies_its_interface() -> None:
    assert isinstance(POLICY, TestReusePolicyInterface)
