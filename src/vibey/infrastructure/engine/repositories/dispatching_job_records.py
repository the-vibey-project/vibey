# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.sql.dml import ReturningUpdate

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.domain.engine.models.dispatch_snapshot import DispatchSnapshot
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.dispatch_statements import DispatchStatements
from vibey.infrastructure.engine.repositories.interfaces.dispatch_outbox_writer_interface import (
    DispatchOutboxWriterInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.dispatch_statements_interface import (
    DispatchStatementsInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.dispatching_job_records_interface import (
    DispatchingJobRecordsInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_queue_reap_store_interface import (
    PostgresQueueReapStoreInterface,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository


class DispatchingJobRecords(PostgresJobRepository, DispatchingJobRecordsInterface):
    """The RabbitMQ backend's job rows (ADR-0044 §4): the PostgreSQL repository, plus a
    dispatch generation and an outbox row in the same transaction as each change that
    makes a job claimable."""

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        writer: DispatchOutboxWriterInterface,
        dispatches: DispatchStatementsInterface | None = None,
        reaper: PostgresQueueReapStoreInterface | None = None,
        telemetry: RepositoryTelemetryInterface | None = None,
    ) -> None:
        super().__init__(orm, reaper=reaper, telemetry=telemetry)
        self._writer = writer
        self._dispatches = DispatchStatements() if dispatches is None else dispatches

    async def _enqueue_on(
        self,
        conn: AsyncConnection,
        request: EnqueueRequest,
        enqueued: Mapping[tuple[UUID, str], UUID],
    ) -> JobRecord:
        record = await super()._enqueue_on(conn, request, enqueued)
        statement = self._dispatches.release_enqueued(record.id)
        row = (await conn.execute(statement)).mappings().first()
        if row is not None:
            await self._writer.write(conn, self._dispatch_from(row))
        return record

    async def _remove_dependencies_on(
        self,
        conn: AsyncConnection,
        job_id: UUID,
        depends_on: Sequence[UUID],
        payload: Mapping[str, object],
    ) -> bool:
        if not await super()._remove_dependencies_on(conn, job_id, depends_on, payload):
            return False
        # A job that now waits on nothing gets its first dispatch.
        statement = self._dispatches.release_enqueued(job_id)
        row = (await conn.execute(statement)).mappings().first()
        if row is not None:
            await self._writer.write(conn, self._dispatch_from(row))
        return True

    async def ack_and_release(
        self, job_id: UUID, *, owner: str
    ) -> tuple[bool, tuple[JobDispatch, ...]]:
        """The fenced ack, and the first dispatch of every job it unblocked, or nothing."""
        async with self._orm.transaction() as conn:
            acked = await conn.execute(self._statements.ack(job_id, owner=owner))
            settled = acked.mappings().first()
            if settled is None:
                return False, ()
            record = self._record(settled)
            statement = self._dispatches.release_dependents(job_id)
            rows = (await conn.execute(statement)).mappings().all()
            released = tuple(self._dispatch_from(row) for row in rows)
            # After every job statement: the append takes the project's `event_seq` row.
            # The ack goes first, so the ledger reads cause before the dispatches it caused.
            await self._events.append(conn, self._drafts.succeeded(record, owner=owner))
            for dispatch in released:
                await self._writer.write(conn, dispatch)
        self._moved(record.project_id, "acked")
        return True, released

    async def ack(self, job_id: UUID, *, owner: str) -> bool:
        return (await self.ack_and_release(job_id, owner=owner))[0]

    async def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> bool:
        statement = self._dispatches.nack_redispatch(job_id, owner=owner, error=error)
        return await self._settle_and_redispatch(
            statement,
            "nacked",
            lambda done: self._drafts.attempt_failed(done, owner=owner, error=error),
        )

    async def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> bool:
        statement = self._dispatches.defer_redispatch(
            job_id, owner=owner, retry_at=retry_at, error=error, keep_last_error=keep_last_error
        )
        return await self._settle_and_redispatch(
            statement,
            "deferred",
            lambda done: self._drafts.deferred(done, owner=owner, error=error),
        )

    async def _settle_and_redispatch(
        self,
        statement: ReturningUpdate[Any],
        transition: str,
        draft: Callable[[JobRecord], LedgerEventDraft],
    ) -> bool:
        """A settle, the next dispatch and the ledger event in one transaction. A row the
        settle failed for good has no next dispatch."""
        async with self._orm.transaction() as conn:
            row = (await conn.execute(statement)).mappings().first()
            if row is None:
                return False
            record = self._record(row)
            await self._events.append(conn, draft(record))
            if record.state is JobState.READY:
                await self._writer.write(conn, self._dispatch_from(row))
        self._transition(row["project_id"], transition)
        return True

    async def claim_dispatched(
        self, dispatch: JobDispatch, *, owner: str, lease: timedelta
    ) -> JobRecord | None:
        """The row a delivery points at, leased to `owner`, or None."""
        statement = self._dispatches.claim_dispatched(dispatch, owner=owner, lease=lease)
        record = await self._ledgered(
            statement,
            lambda held: self._drafts.claimed(held, dispatch_seq=dispatch.dispatch_seq),
        )
        if record is None:
            return None
        self._transition(dispatch.project_id, "claimed")
        return record

    async def snapshot(self, job_id: UUID) -> DispatchSnapshot | None:
        async with self._orm.connect() as conn:
            row = (await conn.execute(self._dispatches.snapshot(job_id))).mappings().first()
        if row is None:
            return None
        return DispatchSnapshot(
            state=str(row["state"]),
            dispatch_seq=int(row["dispatch_seq"]),
            run_after=row["run_after"],
            lease_expires_at=row["lease_expires_at"],
            deps_met=bool(row["deps_met"]),
        )

    async def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> bool:
        return await self._matched(self._dispatches.mark_dispatched(job_id, dispatch_seq))

    async def sweep_lost(self, *, redispatch_after: timedelta, limit: int) -> int:
        """Dispatch again every claimable row whose message looks lost, in one transaction.
        An older generation is re-sent as itself, so it keeps its place in the queue."""
        dispatches = self._dispatches
        written = 0
        async with self._orm.transaction() as conn:
            candidates = dispatches.sweep_candidates(redispatch_after=redispatch_after, limit=limit)
            rows = (await conn.execute(candidates)).mappings().all()
            if not rows:
                return 0
            epoch = int(await conn.scalar(dispatches.sweep_epoch()) or 0)
            for row in rows:
                seq = int(row["dispatch_seq"])
                if seq == 0:
                    await conn.execute(dispatches.sweep_first_dispatch(row["id"]))
                    dispatch, suffix = self._dispatch_from({**row, "dispatch_seq": 1}), ""
                else:
                    await conn.execute(dispatches.mark_dispatched(row["id"], seq))
                    dispatch, suffix = self._dispatch_from(row), f":sweep:{epoch}"
                written += await self._writer.write(conn, dispatch, key_suffix=suffix)
        return written

    async def park_dead_letter(self, dispatch: JobDispatch, *, delivery_limit: int) -> bool:
        """A pointer the broker gave up on becomes a gate, if its row is still claimable."""
        dispatches = self._dispatches
        async with self._orm.transaction() as conn:
            row = (await conn.execute(dispatches.park_dead_letter(dispatch))).mappings().first()
            if row is None:
                return False
            record = self._record(row)
            await self._events.append(
                conn, self._drafts.parked(record, owner=None, reason="dead_lettered")
            )
            prompt = dispatches.dead_letter_prompt(str(row["kind"]), delivery_limit)
            gate = dispatches.dead_letter_gate(row["project_id"], dispatch.job_id, prompt)
            gate_id = (await conn.execute(gate)).scalar_one()
            await conn.execute(dispatches.gate_raised(gate_id))
        self._transition(row["project_id"], "parked")
        return True

    @staticmethod
    def _dispatch_from(row: Any) -> JobDispatch:
        return JobDispatch(
            job_id=row["id"],
            project_id=row["project_id"],
            dispatch_seq=int(row["dispatch_seq"]),
            kind=str(row["kind"]),
            not_before=row["run_after"],
        )
