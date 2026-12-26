# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from uuid import UUID

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.job_event_draft_builder_interface import (
    JobEventDraftBuilderInterface,
)


class JobEventDraftBuilder(JobEventDraftBuilderInterface):
    """Turns a job row into the draft for one queue transition. Stateless.

    The actor is vibey's queue (`engine_id=None`, `TRUSTED`). `produced_at` is the
    time the row's own statement wrote (database time), for the reason
    `PhaseTransitionedDraftBuilder` gives: the event and the row are one snapshot
    of one transaction. A renewal does not touch `updated_at`, so it is dated
    `lease_expires_at - lease`, which is exactly the `now()` the renewal wrote.
    """

    def __init__(
        self, correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation()
    ) -> None:
        self._correlation = correlation

    def enqueued(self, record: JobRecord, *, depends_on: Sequence[UUID]) -> LedgerEventDraft:
        """The job was added to the queue, with the dependencies it waits on."""
        fields: dict[str, object] = {
            "idempotency_key": record.idempotency_key,
            "priority": record.priority,
            "run_after": self._iso(record.run_after),
            "work_item_id": record.work_item_id,
            "depends_on": [str(dependency) for dependency in depends_on],
            "job_payload": dict(record.payload),
            "requirement": dict(record.requirement),
        }
        return self._draft(record, EventKind.JOB_ENQUEUED, record.created_at, fields)

    def claimed(self, record: JobRecord, *, dispatch_seq: int | None = None) -> LedgerEventDraft:
        """A worker leased the job."""
        fields: dict[str, object] = {
            "owner": record.lease_owner,
            "lease_expires_at": self._iso(record.lease_expires_at),
            "assigned_engine": record.assigned_engine,
        }
        if dispatch_seq is not None:
            fields["dispatch_seq"] = dispatch_seq
        return self._draft(record, EventKind.JOB_CLAIMED, record.updated_at, fields)

    def lease_renewed(self, record: JobRecord, *, lease: timedelta) -> LedgerEventDraft:
        """The holder extended its lease; dated at the renewal."""
        if record.lease_expires_at is None:
            raise ValueError(f"job {record.id} was renewed but carries no lease expiry")
        fields: dict[str, object] = {
            "owner": record.lease_owner,
            "lease_expires_at": record.lease_expires_at.isoformat(),
            "lease_seconds": lease.total_seconds(),
        }
        return self._draft(
            record, EventKind.JOB_LEASE_RENEWED, record.lease_expires_at - lease, fields
        )

    def succeeded(self, record: JobRecord, *, owner: str) -> LedgerEventDraft:
        """The job completed."""
        fields: dict[str, object] = {"owner": owner}
        return self._draft(record, EventKind.JOB_SUCCEEDED, record.updated_at, fields)

    def attempt_failed(
        self, record: JobRecord, *, owner: str, error: Mapping[str, object]
    ) -> LedgerEventDraft:
        """An attempt failed; `final` says whether the job is done."""
        fields: dict[str, object] = {
            "owner": owner,
            "error": dict(error),
            "run_after": self._iso(record.run_after),
            "final": record.state is JobState.FAILED,
        }
        return self._draft(record, EventKind.JOB_ATTEMPT_FAILED, record.updated_at, fields)

    def deferred(
        self, record: JobRecord, *, owner: str, error: Mapping[str, object]
    ) -> LedgerEventDraft:
        """The job was put back to run later."""
        fields: dict[str, object] = {
            "owner": owner,
            "error": dict(error),
            "retry_at": self._iso(record.run_after),
        }
        return self._draft(record, EventKind.JOB_DEFERRED, record.updated_at, fields)

    def parked(
        self, record: JobRecord, *, owner: str | None, reason: str | None = None
    ) -> LedgerEventDraft:
        """The job waits on a person."""
        fields: dict[str, object] = {"owner": owner, "reason": reason}
        return self._draft(record, EventKind.JOB_PARKED, record.updated_at, fields)

    def attempts_granted(self, record: JobRecord, *, owner: str) -> LedgerEventDraft:
        """The job was given more attempts."""
        fields: dict[str, object] = {"owner": owner}
        return self._draft(record, EventKind.JOB_ATTEMPTS_GRANTED, record.updated_at, fields)

    def lease_expired(
        self, record: JobRecord, *, expired_owner: str | None, expired_at: datetime | None
    ) -> LedgerEventDraft:
        """A lease ran out without a settlement."""
        fields: dict[str, object] = {
            "expired_owner": expired_owner,
            "expired_at": self._iso(expired_at),
        }
        return self._draft(record, EventKind.JOB_LEASE_EXPIRED, record.updated_at, fields)

    def released(
        self, record: JobRecord, *, gate_id: UUID, gate_kind: str, answered_by: str | None
    ) -> LedgerEventDraft:
        """A gate answer released the parked job."""
        fields: dict[str, object] = {
            "gate_id": str(gate_id),
            "gate_kind": gate_kind,
            "answered_by": answered_by,
        }
        return self._draft(record, EventKind.JOB_RELEASED, record.updated_at, fields)

    def dispatched(
        self, record: JobRecord, *, dispatch_seq: int, not_before: datetime, key: str
    ) -> LedgerEventDraft:
        """The job was published to the broker."""
        fields: dict[str, object] = {
            "dispatch_seq": dispatch_seq,
            "not_before": not_before.isoformat(),
            "key": key,
        }
        return self._draft(record, EventKind.JOB_DISPATCHED, record.updated_at, fields)

    @staticmethod
    def _iso(moment: datetime | None) -> str | None:
        return None if moment is None else moment.isoformat()

    def _draft(
        self,
        record: JobRecord,
        kind: EventKind,
        produced_at: datetime,
        fields: Mapping[str, object],
    ) -> LedgerEventDraft:
        phase = record.phase
        if not isinstance(phase, Phase):
            # Writers stay strict (vibey#287): never ledger a phase this vibey cannot vouch for.
            raise ValueError(
                f"job {record.id} is in phase {phase.value!r}, which this vibey does not "
                "know; it will not ledger it"
            )
        payload: dict[str, object] = {
            "job_kind": record.kind,
            "state": record.state.value,
            "attempts": record.attempts,
            "max_attempts": record.max_attempts,
            **fields,
        }
        return LedgerEventDraft(
            project_id=record.project_id,
            cycle=record.cycle,
            phase=phase,
            kind=kind,
            engine_id=None,
            job_id=record.id,
            causation_id=None,
            correlation_id=self._correlation.for_project(record.project_id).value,
            provenance=Provenance.TRUSTED,
            produced_at=produced_at,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
