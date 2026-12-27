# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a dispatch that could not be claimed means (ADR-0044 section 5, issue #354)."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.models.dispatch_decision import DispatchDecision
from vibey.domain.engine.models.dispatch_snapshot import DispatchSnapshot
from vibey.domain.engine.models.dispatch_verdict import DispatchVerdict
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.dispatch_miss_policy import DispatchMissPolicy
from vibey.domain.engine.services.dispatch_policy import DispatchPolicy
from vibey.domain.engine.services.interfaces.dispatch_miss_policy_interface import (
    DispatchMissPolicyInterface,
)

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
POLICY = DispatchMissPolicy()
SEQ = 7


def _snap(**change: object) -> DispatchSnapshot:
    fields: dict[str, object] = {
        "state": "ready",
        "dispatch_seq": SEQ,
        "run_after": NOW - timedelta(minutes=1),
        "lease_expires_at": None,
        "deps_met": True,
    }
    return DispatchSnapshot(**{**fields, **change})  # type: ignore[arg-type]


def _decide(snapshot: DispatchSnapshot | None, seq: int = SEQ) -> DispatchDecision:
    return POLICY.decide(snapshot, seq, NOW)


def test_rule_a_unknown_job_drops() -> None:
    assert _decide(None) == DispatchDecision(DispatchVerdict.DROP, None, "unknown job")


def test_rule_b_stale_generation_drops() -> None:
    for seq in (SEQ - 1, SEQ + 1):
        assert _decide(_snap(), seq) == DispatchDecision(
            DispatchVerdict.DROP, None, "stale generation"
        )
    # Staleness outranks everything below it: a live lease on a newer generation is still stale.
    live = _snap(state="leased", lease_expires_at=NOW + timedelta(minutes=5))
    assert _decide(live, SEQ + 1).reason == "stale generation"


@pytest.mark.parametrize(
    "state",
    [
        JobState.SUCCEEDED.value,
        JobState.FAILED.value,
        JobState.CANCELLED.value,
        JobState.AWAITING_HUMAN.value,
        JobState.AWAITING_CAPACITY.value,
        "a_state_a_newer_vibey_added",
        "",
    ],
)
def test_rule_c_unclaimable_states_drop(state: str) -> None:
    assert _decide(_snap(state=state)) == DispatchDecision(
        DispatchVerdict.DROP, None, f"not claimable: {state}"
    )


def test_rule_d_a_live_lease_redelays_past_the_lease() -> None:
    lease = NOW + timedelta(minutes=5)
    decision = _decide(_snap(state="leased", lease_expires_at=lease))
    assert decision == DispatchDecision(DispatchVerdict.REDELAY, lease, "held by a live lease")


def test_rule_d_waits_for_run_after_when_it_is_later_than_the_lease() -> None:
    later = NOW + timedelta(minutes=30)
    snap = _snap(state="leased", lease_expires_at=NOW + timedelta(minutes=5), run_after=later)
    assert _decide(snap).not_before == later


def test_rule_d_a_lease_expiring_exactly_now_is_still_live() -> None:
    decision = _decide(_snap(state="leased", lease_expires_at=NOW))
    assert decision.reason == "held by a live lease"
    assert decision.not_before == NOW


@pytest.mark.parametrize("lease", [None, NOW - timedelta(seconds=1)], ids=["no lease", "expired"])
def test_a_leased_row_without_a_live_lease_falls_through(lease: datetime | None) -> None:
    decision = _decide(_snap(state="leased", lease_expires_at=lease))
    assert decision == DispatchDecision(DispatchVerdict.REDELAY, NOW, "claim raced; retry now")
    later = _decide(
        _snap(state="leased", lease_expires_at=lease, run_after=NOW + timedelta(hours=1))
    )
    assert later.reason == "not due"


def test_rule_e_a_blocked_ready_row_drops() -> None:
    assert _decide(_snap(deps_met=False)) == DispatchDecision(
        DispatchVerdict.DROP, None, "blocked; its release will dispatch it"
    )
    # Blocked outranks not-due: the release re-dispatches it when it is ready.
    assert _decide(_snap(deps_met=False, run_after=NOW + timedelta(hours=1))).verdict is (
        DispatchVerdict.DROP
    )


def test_rule_e_does_not_apply_to_a_leased_row() -> None:
    snap = _snap(state="leased", deps_met=False)
    assert _decide(snap).verdict is DispatchVerdict.REDELAY


def test_rule_f_not_due_redelays_until_run_after() -> None:
    later = NOW + timedelta(seconds=30)
    assert _decide(_snap(run_after=later)) == DispatchDecision(
        DispatchVerdict.REDELAY, later, "not due"
    )


def test_rule_g_race_redelays_now() -> None:
    assert _decide(_snap()) == DispatchDecision(
        DispatchVerdict.REDELAY, NOW, "claim raced; retry now"
    )
    assert _decide(_snap(run_after=NOW)).reason == "claim raced; retry now"


_MOMENTS = st.datetimes(
    min_value=datetime(2000, 1, 1), max_value=datetime(2100, 1, 1), timezones=st.just(UTC)
)


@given(
    state=st.sampled_from([*(s.value for s in JobState), "unknown_state"]),
    dispatch_seq=st.integers(0, 5),
    message_seq=st.integers(0, 5),
    run_after=_MOMENTS,
    lease=st.none() | _MOMENTS,
    deps_met=st.booleans(),
    now=_MOMENTS,
    known=st.booleans(),
)
def test_properties_hold_for_any_snapshot(
    state: str,
    dispatch_seq: int,
    message_seq: int,
    run_after: datetime,
    lease: datetime | None,
    deps_met: bool,
    now: datetime,
    known: bool,
) -> None:
    snapshot = DispatchSnapshot(state, dispatch_seq, run_after, lease, deps_met) if known else None
    decision = POLICY.decide(snapshot, message_seq, now)
    if snapshot is None or snapshot.dispatch_seq != message_seq:
        assert decision.verdict is DispatchVerdict.DROP
    if decision.verdict is DispatchVerdict.REDELAY:
        assert decision.not_before is not None
        assert decision.not_before >= now
    else:
        assert decision.not_before is None
    assert decision.reason


def test_policy_satisfies_its_interface() -> None:
    assert isinstance(POLICY, DispatchMissPolicyInterface)
    assert isinstance(DispatchPolicy.dispatch_miss_policy(), DispatchMissPolicyInterface)
