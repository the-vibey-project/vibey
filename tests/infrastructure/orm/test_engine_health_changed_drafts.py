# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which engine health changes are transitions, and what their ledger event says (vibey#641)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.services.engine_health_changed_draft_builder import (
    EngineHealthChangedDraftBuilder,
)

NOW = datetime(2026, 9, 22, tzinfo=UTC)
BUILDER = EngineHealthChangedDraftBuilder()


def _record(**overrides: object) -> EngineHealthRecord:
    record = EngineHealthRecord(
        project_id=uuid4(),
        engine_id=EngineId.CLAUDELOOP,
        installed=True,
        version="1.0",
        conformance_ok=True,
        conformance_at=NOW,
        auth_ok_at=NOW,
        circuit="closed",
        capacity_state=None,
        resets_at=None,
        probe_next_at=None,
        probe_attempt=0,
        consecutive_fail=0,
        ewma_failure=0.0,
        cost_usd_cycle=0.0,
        selected_count=0,
    )
    return replace(record, **overrides)  # type: ignore[arg-type]


def test_a_first_write_changes_every_tracked_field() -> None:
    assert BUILDER.changed(None, _record()) == EngineHealthChangedDraftBuilder.TRACKED


@pytest.mark.parametrize(
    "overrides",
    [
        {"selected_count": 9},
        {"cost_usd_cycle": 4.5},
        {"auth_ok_at": NOW + timedelta(hours=1)},
        {"conformance_at": NOW + timedelta(hours=1)},
    ],
)
def test_counters_and_recheck_times_are_not_transitions(overrides: dict[str, object]) -> None:
    before = _record()
    assert BUILDER.changed(before, replace(before, **overrides)) == ()  # type: ignore[arg-type]


def test_changed_names_what_differs_in_the_tracked_order() -> None:
    before = _record()
    after = replace(before, auth_ok_at=None, circuit="open", consecutive_fail=1)
    assert BUILDER.changed(before, after) == ("auth_ok", "circuit", "consecutive_fail")


def test_the_draft_carries_both_sides_and_the_delivery_it_belongs_to() -> None:
    before = _record()
    after = replace(before, circuit="open")
    draft = BUILDER.build(before=before, after=after, cycle=3, phase=Phase.BUILD, produced_at=NOW)
    assert draft.kind is EventKind.ENGINE_HEALTH_CHANGED
    assert draft.provenance is Provenance.TRUSTED
    assert (draft.cycle, draft.phase, draft.produced_at) == (3, Phase.BUILD, NOW)
    assert (draft.engine_id, draft.job_id, draft.causation_id) == (None, None, None)
    assert draft.correlation_id == DeliveryCorrelation().for_project(after.project_id).value
    assert draft.payload["engine_id"] == "claudeloop"
    assert draft.payload["changed"] == ["circuit"]
    assert draft.payload["before"] == BUILDER.state_of(before)
    assert draft.payload["after"] == BUILDER.state_of(after)
    assert draft.digest == Ledger.digest_event(draft.payload)


def test_a_first_write_has_no_before() -> None:
    draft = BUILDER.build(
        before=None, after=_record(), cycle=1, phase=Phase.DESIGN, produced_at=NOW
    )
    assert draft.payload["before"] is None


def test_a_phase_this_vibey_does_not_know_is_refused() -> None:
    with pytest.raises(ValueError, match="does not know"):
        BUILDER.build(
            before=None,
            after=_record(),
            cycle=1,
            phase=UnrecognizedPhase("from-the-future"),
            produced_at=NOW,
        )


def test_nothing_changed_is_refused() -> None:
    record = _record()
    with pytest.raises(ValueError, match="no tracked engine health field changed"):
        BUILDER.build(before=record, after=record, cycle=1, phase=Phase.BUILD, produced_at=NOW)


@given(
    capacity=st.sampled_from([None, "WindowExhausted", "CreditsExhausted", "AuthFailed"]),
    resets_at=st.one_of(st.none(), st.just(NOW)),
)
def test_credits_never_carry_a_deadline_into_the_ledger(
    capacity: str | None, resets_at: datetime | None
) -> None:
    state = BUILDER.state_of(_record(capacity_state=capacity, resets_at=resets_at))
    assert ("resets_at" in state) is (capacity != "CreditsExhausted")
