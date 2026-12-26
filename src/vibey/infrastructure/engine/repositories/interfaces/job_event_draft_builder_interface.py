# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JobEventDraftBuilder` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft


@runtime_checkable
class JobEventDraftBuilderInterface(Protocol):
    def enqueued(self, record: JobRecord, *, depends_on: Sequence[UUID]) -> LedgerEventDraft:
        """The job was added to the queue, with the dependencies it waits on."""
        ...

    def claimed(self, record: JobRecord, *, dispatch_seq: int | None = None) -> LedgerEventDraft:
        """A worker leased the job."""
        ...

    def lease_renewed(self, record: JobRecord, *, lease: timedelta) -> LedgerEventDraft:
        """The holder extended its lease; dated at the renewal."""
        ...

    def succeeded(self, record: JobRecord, *, owner: str) -> LedgerEventDraft:
        """The job completed."""
        ...

    def attempt_failed(
        self, record: JobRecord, *, owner: str, error: Mapping[str, object]
    ) -> LedgerEventDraft:
        """An attempt failed; `final` says whether the job is done."""
        ...

    def deferred(
        self, record: JobRecord, *, owner: str, error: Mapping[str, object]
    ) -> LedgerEventDraft:
        """The job was put back to run later."""
        ...

    def parked(
        self, record: JobRecord, *, owner: str | None, reason: str | None = None
    ) -> LedgerEventDraft:
        """The job waits on a person."""
        ...

    def attempts_granted(self, record: JobRecord, *, owner: str) -> LedgerEventDraft:
        """The job was given more attempts."""
        ...

    def lease_expired(
        self, record: JobRecord, *, expired_owner: str | None, expired_at: datetime | None
    ) -> LedgerEventDraft:
        """A lease ran out without a settlement."""
        ...

    def released(
        self, record: JobRecord, *, gate_id: UUID, gate_kind: str, answered_by: str | None
    ) -> LedgerEventDraft:
        """A gate answer released the parked job."""
        ...

    def dispatched(
        self, record: JobRecord, *, dispatch_seq: int, not_before: datetime, key: str
    ) -> LedgerEventDraft:
        """The job was published to the broker."""
        ...
