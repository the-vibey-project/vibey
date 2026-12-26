# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job lifecycle's event kinds and their one draft builder (#620, sub-doctrine 7.c)."""

import dataclasses
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.job_event_draft_builder_interface import (
    JobEventDraftBuilderInterface,
)
from vibey.infrastructure.engine.repositories.job_event_draft_builder import JobEventDraftBuilder

T = datetime(2026, 9, 18, 12, 0, tzinfo=UTC)
DRAFTS = JobEventDraftBuilder()
LEASE = timedelta(seconds=30)
DEPENDS = (UUID(int=1), UUID(int=2))
NEW_KINDS = {
    EventKind.JOB_ENQUEUED,
    EventKind.JOB_CLAIMED,
    EventKind.JOB_LEASE_RENEWED,
    EventKind.JOB_SUCCEEDED,
    EventKind.JOB_ATTEMPT_FAILED,
    EventKind.JOB_DEFERRED,
    EventKind.JOB_PARKED,
    EventKind.JOB_ATTEMPTS_GRANTED,
    EventKind.JOB_LEASE_EXPIRED,
    EventKind.JOB_RELEASED,
    EventKind.JOB_DISPATCHED,
}


def _record(**changes: object) -> JobRecord:
    base = JobRecord(
        id=uuid4(),
        project_id=uuid4(),
        cycle=2,
        phase=Phase.BUILD,
        kind="build.implement",
        state=JobState.LEASED,
        priority=5,
        work_item_id="wi-1",
        payload={"item": "a"},
        requirement={"effort": "low"},
        idempotency_key="k1",
        attempts=1,
        max_attempts=3,
        run_after=T,
        lease_owner="w1",
        lease_expires_at=T + LEASE,
        assigned_engine="claudeloop",
        last_error=None,
        created_at=T - timedelta(minutes=1),
        updated_at=T,
    )
    return dataclasses.replace(base, **changes)  # type: ignore[arg-type]


CALLS: dict[str, Callable[[JobRecord], LedgerEventDraft]] = {
    "enqueued": lambda r: DRAFTS.enqueued(r, depends_on=DEPENDS),
    "claimed": lambda r: DRAFTS.claimed(r, dispatch_seq=3),
    "lease_renewed": lambda r: DRAFTS.lease_renewed(r, lease=LEASE),
    "succeeded": lambda r: DRAFTS.succeeded(r, owner="w1"),
    "attempt_failed": lambda r: DRAFTS.attempt_failed(r, owner="w1", error={"m": "no"}),
    "deferred": lambda r: DRAFTS.deferred(r, owner="w1", error={"m": "wait"}),
    "parked": lambda r: DRAFTS.parked(r, owner=None, reason="gate"),
    "attempts_granted": lambda r: DRAFTS.attempts_granted(r, owner="w1"),
    "lease_expired": lambda r: DRAFTS.lease_expired(r, expired_owner="w1", expired_at=T),
    "released": lambda r: DRAFTS.released(
        r, gate_id=UUID(int=9), gate_kind="review", answered_by="op"
    ),
    "dispatched": lambda r: DRAFTS.dispatched(r, dispatch_seq=4, not_before=T, key="q.build"),
}


def test_the_job_kinds_are_the_eleven_new_ones_beside_the_four_that_existed() -> None:
    older = {
        EventKind.JOB_PRIORITY_BUMPED,
        EventKind.JOB_PRIORITY_UNBUMPED,
        EventKind.JOB_PRIORITY_REFUSED,
        EventKind.JOB_FAILED,
    }
    assert {k for k in EventKind if k.name.startswith("JOB_")} - older == NEW_KINDS
    assert {CALLS[name](_record()).kind for name in CALLS} == NEW_KINDS


def test_the_eleven_job_kinds_are_withheld_by_default() -> None:
    assert NEW_KINDS <= PublicationPolicy.WITHHELD_KINDS
    assert not NEW_KINDS & set(PublicationPolicy.DEFAULT_ALLOWLIST)


def test_enqueued_names_the_request_and_its_dependencies() -> None:
    record = _record()
    draft = CALLS["enqueued"](record)
    assert draft.produced_at == record.created_at
    assert draft.payload["depends_on"] == [str(d) for d in DEPENDS]
    assert draft.payload["idempotency_key"] == "k1"
    assert draft.payload["job_payload"] == {"item": "a"}
    assert draft.payload["requirement"] == {"effort": "low"}
    assert draft.payload["job_kind"] == "build.implement"
    assert draft.payload["run_after"] == T.isoformat()


def test_claimed_carries_owner_lease_and_only_a_given_generation() -> None:
    bare = DRAFTS.claimed(_record())
    assert "dispatch_seq" not in bare.payload
    assert (bare.payload["owner"], bare.payload["assigned_engine"]) == ("w1", "claudeloop")
    assert CALLS["claimed"](_record()).payload["dispatch_seq"] == 3
    assert DRAFTS.claimed(_record(lease_expires_at=None)).payload["lease_expires_at"] is None


def test_a_renewal_is_dated_at_the_renewal_not_the_expiry() -> None:
    draft = CALLS["lease_renewed"](_record())
    assert draft.produced_at == T
    assert draft.payload["lease_seconds"] == 30.0


def test_a_renewal_without_an_expiry_is_refused() -> None:
    with pytest.raises(ValueError, match="was renewed but carries no lease expiry"):
        CALLS["lease_renewed"](_record(lease_expires_at=None))


def test_attempt_failed_says_whether_it_was_final() -> None:
    assert CALLS["attempt_failed"](_record(state=JobState.READY)).payload["final"] is False
    assert CALLS["attempt_failed"](_record(state=JobState.FAILED)).payload["final"] is True


def test_deferred_carries_retry_at_and_error() -> None:
    payload = CALLS["deferred"](_record()).payload
    assert (payload["retry_at"], payload["error"]) == (T.isoformat(), {"m": "wait"})


def test_parked_expired_released_and_dispatched_carry_their_fields() -> None:
    parked = CALLS["parked"](_record()).payload
    assert (parked["owner"], parked["reason"]) == (None, "gate")
    expired = CALLS["lease_expired"](_record()).payload
    assert (expired["expired_owner"], expired["expired_at"]) == ("w1", T.isoformat())
    assert (
        DRAFTS.lease_expired(_record(), expired_owner=None, expired_at=None).payload["expired_at"]
        is None
    )
    released = CALLS["released"](_record()).payload
    assert released["gate_id"] == str(UUID(int=9))
    assert (released["gate_kind"], released["answered_by"]) == ("review", "op")
    dispatched = CALLS["dispatched"](_record()).payload
    assert (dispatched["dispatch_seq"], dispatched["key"]) == (4, "q.build")
    assert dispatched["not_before"] == T.isoformat()


@pytest.mark.parametrize("name", list(CALLS))
def test_every_draft_is_trusted_unattributed_and_correlated(name: str) -> None:
    record = _record()
    draft = CALLS[name](record)
    assert draft.engine_id is None and draft.causation_id is None
    assert draft.provenance is Provenance.TRUSTED
    assert (draft.job_id, draft.project_id) == (record.id, record.project_id)
    assert (draft.cycle, draft.phase) == (2, Phase.BUILD)
    expected = Correlation.delivery_correlation().for_project(record.project_id).value
    assert draft.correlation_id == expected
    assert draft.digest == Ledger.digest_event(draft.payload)
    assert draft.payload["state"] == "leased"
    assert (draft.payload["attempts"], draft.payload["max_attempts"]) == (1, 3)


@pytest.mark.parametrize("name", list(CALLS))
def test_every_payload_survives_a_json_round_trip(name: str) -> None:
    draft = CALLS[name](_record())
    assert json.loads(json.dumps(draft.payload)) == draft.payload


@pytest.mark.parametrize("name", list(CALLS))
def test_a_job_in_an_unknown_phase_is_not_ledgered(name: str) -> None:
    with pytest.raises(ValueError, match="FUTURE_PHASE"):
        CALLS[name](_record(phase=UnrecognizedPhase("FUTURE_PHASE")))


def test_the_builder_is_its_declared_seam() -> None:
    assert isinstance(DRAFTS, JobEventDraftBuilderInterface)
