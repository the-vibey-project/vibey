# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.domain.engine.models.dispatch_snapshot import DispatchSnapshot
from vibey.domain.engine.services.job_dispatch import JobDispatch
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

    async def ack_and_release(
        self, job_id: UUID, *, owner: str
    ) -> tuple[bool, tuple[JobDispatch, ...]]:
        """The fenced ack, and the first dispatch of every job it unblocked, or nothing."""
        async with self._orm.transaction() as conn:
            project: UUID | None = await conn.scalar(self._statements.ack(job_id, owner=owner))
            if project is None:
                return False, ()
            statement = self._dispatches.release_dependents(job_id)
            rows = (await conn.execute(statement)).mappings().all()
            released = tuple(self._dispatch_from(row) for row in rows)
            for dispatch in released:
                await self._writer.write(conn, dispatch)
        self._moved(project, "acked")
        return True, released

    async def ack(self, job_id: UUID, *, owner: str) -> bool:
        return (await self.ack_and_release(job_id, owner=owner))[0]

    async def claim_dispatched(
        self, dispatch: JobDispatch, *, owner: str, lease: timedelta
    ) -> JobRecord | None:
        """The row a delivery points at, leased to `owner`, or None."""
        statement = self._dispatches.claim_dispatched(dispatch, owner=owner, lease=lease)
        async with self._orm.transaction() as conn:
            row = (await conn.execute(statement)).mappings().first()
        if row is None:
            return None
        self._transition(dispatch.project_id, "claimed")
        return self._record(row)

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

    @staticmethod
    def _dispatch_from(row: Any) -> JobDispatch:
        return JobDispatch(
            job_id=row["id"],
            project_id=row["project_id"],
            dispatch_seq=int(row["dispatch_seq"]),
            kind=str(row["kind"]),
            not_before=row["run_after"],
        )
