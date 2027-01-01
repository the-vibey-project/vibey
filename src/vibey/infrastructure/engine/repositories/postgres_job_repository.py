# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.sql.dml import ReturningUpdate

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.domain.engine.models.dependency_removal_refused import (
    DependencyRemovalRefused,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reap_thresholds import (
    ReapThresholds,
)
from vibey.domain.engine.services.job import Job, StoredJobState
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.job_event_draft_builder_interface import (
    JobEventDraftBuilderInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.job_statements_interface import (
    JobStatementsInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_job_repository_interface import (
    PostgresJobRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_queue_reap_store_interface import (
    PostgresQueueReapStoreInterface,
)
from vibey.infrastructure.engine.repositories.job_event_draft_builder import JobEventDraftBuilder
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.job_statements import JobStatements
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.postgres_queue_reap_store import (
    PostgresQueueReapStore,
)
from vibey.infrastructure.engine.repositories.queue_reap_store_support import QueueReapStoreSupport
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)


class PostgresJobRepository(PostgresJobRepositoryInterface):
    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        reaper: PostgresQueueReapStoreInterface | None = None,
        reap_thresholds: ReapThresholds = QueueReapStoreSupport.DEFAULT_THRESHOLDS,
        telemetry: RepositoryTelemetryInterface | None = None,
        statements: JobStatementsInterface | None = None,
        events: EventAppenderInterface | None = None,
        drafts: JobEventDraftBuilderInterface | None = None,
    ) -> None:
        self._orm = orm
        self._statements = JobStatements() if statements is None else statements
        # Every queue transition is a ledger event, appended on the connection and inside
        # the transaction that writes the row (sub-doctrine 7.c).
        self._events = LedgerRepository.default_event_appender() if events is None else events
        self._drafts = JobEventDraftBuilder() if drafts is None else drafts
        # Reports each committed transition (`[telemetry.otlp]`); None reports nothing.
        self._telemetry = telemetry
        # `reap` is the queue reaper's lease reap (ADR-0056): bounded by each job's
        # attempts, and recorded on the ledger in the same transaction as each move.
        self._reaper = (
            PostgresQueueReapStore(orm, thresholds=reap_thresholds) if reaper is None else reaper
        )

    def _transition(self, project_id: UUID, transition: str) -> None:
        if self._telemetry is not None:
            self._telemetry.record_job_transition(project_id, transition)

    def _moved(self, project: UUID | None, transition: str) -> bool:
        """A lease-guarded write returns the job's project when it matched a row and None
        when it did not (a lost lease), and only a write that happened is reported."""
        if project is None:
            return False
        self._transition(project, transition)
        return True

    async def enqueue(self, request: EnqueueRequest) -> JobRecord:
        async with self._orm.transaction() as conn:
            record = await self._enqueue_on(conn, request, {})
        self._transition(record.project_id, "enqueued")
        return record

    async def enqueue_batch(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]:
        # One transaction for the lot: an exception part-way through -- a
        # key that resolves to nothing, a constraint, a dropped connection,
        # a killed worker -- rolls back every row the batch already wrote.
        async with self._orm.transaction() as conn:
            enqueued: dict[tuple[UUID, str], UUID] = {}
            records: list[JobRecord] = []
            for request in requests:
                record = await self._enqueue_on(conn, request, enqueued)
                enqueued[(record.project_id, record.idempotency_key)] = record.id
                records.append(record)
        # After the commit: a rolled-back batch enqueued nothing.
        for record in records:
            self._transition(record.project_id, "enqueued")
        return tuple(records)

    async def enqueue_on(self, conn: AsyncConnection, request: EnqueueRequest) -> JobRecord:
        return await self._enqueue_on(conn, request, {})

    async def _enqueue_on(
        self,
        conn: AsyncConnection,
        request: EnqueueRequest,
        enqueued: Mapping[tuple[UUID, str], UUID],
    ) -> JobRecord:
        """One enqueue inside the caller's transaction. `enqueued` holds the
        ids this transaction has already made, so `depends_on_keys` can name
        a job that is not visible outside it yet."""
        depends_on = [*request.depends_on]
        for key in request.depends_on_keys:
            depends_on.append(await self._job_id(conn, request.project_id, key, enqueued))

        statements = self._statements
        row = (await conn.execute(statements.insert_job(request))).mappings().first()

        if row is None:
            existing = statements.by_key(request.project_id, request.idempotency_key)
            row = (await conn.execute(existing)).mappings().first()
            if row is None:
                raise LookupError(
                    "enqueue: conflicting idempotency key but no existing row found "
                    f"(project_id={request.project_id}, key={request.idempotency_key!r})"
                )
            return self._record(row)

        job_id = row["id"]
        for dep_id in depends_on:
            await conn.execute(statements.insert_dependency(job_id, dep_id))

        # `pg_notify`, inside the transaction: delivered at commit (and a rolled-back
        # batch announces nothing), with duplicates in one transaction folded.
        # The append follows every job statement: it takes the project's `event_seq` row,
        # so a transaction never waits on a job row while holding it.
        record = self._record(row)
        await self._events.append(conn, self._drafts.enqueued(record, depends_on=depends_on))
        await conn.execute(statements.notify_ready(request.project_id))
        return record

    async def _job_id(
        self,
        conn: AsyncConnection,
        project_id: UUID,
        key: str,
        enqueued: Mapping[tuple[UUID, str], UUID],
    ) -> UUID:
        """The id of the job `key` names: made earlier in this transaction,
        or already committed. A key that names neither is a caller bug, and
        raising is what rolls the batch back instead of enqueueing a job with
        a dependency silently missing."""
        made = enqueued.get((project_id, key))
        if made is not None:
            return made
        existing: UUID | None = await conn.scalar(self._statements.id_by_key(project_id, key))
        if existing is None:
            raise LookupError(
                f"enqueue: depends_on_keys names {key!r}, which is neither an earlier "
                f"request of this batch nor an enqueued job (project_id={project_id})"
            )
        return existing

    def _record(self, row: Any) -> JobRecord:
        return JobRepositorySupport.strict_job_rows().to_record(dict(row))

    async def list_for_cycle(
        self, project_id: UUID, *, cycle: int, kind: str
    ) -> tuple[JobRecord, ...]:
        statement = self._statements.list_for_cycle(project_id, cycle=cycle, kind=kind)
        async with self._orm.connect() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(self._record(row) for row in rows)

    async def claim(self, project_id: UUID, *, owner: str, lease: timedelta) -> JobRecord | None:
        statement = self._statements.claim(project_id, owner=owner, lease=lease)
        record = await self._ledgered(statement, self._drafts.claimed)
        if record is None:
            return None
        self._transition(project_id, "claimed")
        return record

    async def claimable_projects(self) -> tuple[UUID, ...]:
        async with self._orm.connect() as conn:
            rows = (await conn.execute(self._statements.claimable_projects())).mappings().all()
        return tuple(row["project_id"] for row in rows)

    async def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> bool:
        record = await self._ledgered(
            self._statements.heartbeat(job_id, owner=owner, lease=lease),
            lambda held: self._drafts.lease_renewed(held, lease=lease),
        )
        return record is not None

    async def ack(self, job_id: UUID, *, owner: str) -> bool:
        # The lease guard is also the replay guard: a replayed or stale ack matches no
        # row, so it writes no event.
        record = await self._ledgered(
            self._statements.ack(job_id, owner=owner),
            lambda done: self._drafts.succeeded(done, owner=owner),
        )
        return self._moved(None if record is None else record.project_id, "acked")

    async def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> bool:
        record = await self._ledgered(
            self._statements.nack(job_id, owner=owner, error=error),
            lambda done: self._drafts.attempt_failed(done, owner=owner, error=error),
        )
        return self._moved(None if record is None else record.project_id, "nacked")

    async def remove_dependencies(
        self, job_id: UUID, depends_on: Sequence[UUID], payload: Mapping[str, object]
    ) -> bool:
        try:
            async with self._orm.transaction() as conn:
                return await self._remove_dependencies_on(conn, job_id, depends_on, payload)
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) != "42501":  # insufficient_privilege
                raise
            raise DependencyRemovalRefused(
                "the database role vibey runs as may delete nothing; run this once with "
                "the owner's database URL, the one `vibey migrate` uses"
            ) from exc

    async def _remove_dependencies_on(
        self,
        conn: AsyncConnection,
        job_id: UUID,
        depends_on: Sequence[UUID],
        payload: Mapping[str, object],
    ) -> bool:
        # The update locks the job's row, so a claim skips it until the edges are gone.
        result = await conn.execute(self._statements.replace_payload(job_id, payload))
        if result.first() is None:
            return False
        await conn.execute(self._statements.delete_dependencies(job_id, depends_on))
        return True

    async def replace_payload(self, job_id: UUID, payload: Mapping[str, object]) -> bool:
        async with self._orm.transaction() as conn:
            result = await conn.execute(self._statements.replace_payload(job_id, payload))
            return result.first() is not None

    async def park(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object] | None = None
    ) -> bool:
        record = await self._ledgered(
            self._statements.park(job_id, owner=owner, error=error),
            lambda done: self._drafts.parked(done, owner=owner),
        )
        return self._moved(None if record is None else record.project_id, "parked")

    async def grant_attempts(self, job_id: UUID, *, owner: str, max_attempts: int) -> bool:
        record = await self._ledgered(
            self._statements.grant_attempts(job_id, owner=owner, max_attempts=max_attempts),
            lambda held: self._drafts.attempts_granted(held, owner=owner),
        )
        return record is not None

    async def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> bool:
        record = await self._ledgered(
            self._statements.defer(
                job_id,
                owner=owner,
                retry_at=retry_at,
                error=error,
                keep_last_error=keep_last_error,
            ),
            lambda done: self._drafts.deferred(done, owner=owner, error=error),
        )
        return self._moved(None if record is None else record.project_id, "deferred")

    async def reap(self) -> int:
        """Every expired lease: requeued while attempts remain, parked with a
        `delivery_exhausted` gate once they are spent, each with its `QueueReaped` event.
        The count is of reaps that were written, never of rows that were merely seen."""
        reaped = len(await self._reaper.reap_leases())
        if self._telemetry is not None:
            self._telemetry.record_leases_reaped(reaped)
        return reaped

    async def recover_leased(self, project_id: UUID | None) -> int:
        async with self._orm.transaction() as conn:
            return int((await conn.execute(self._statements.recover_leased(project_id))).rowcount)

    async def count_leased(self, project_id: UUID | None) -> int:
        async with self._orm.connect() as conn:
            return int(await conn.scalar(self._statements.count_leased(project_id)))

    async def assign_engine(self, job_id: UUID, *, owner: str, engine_id: EngineId) -> bool:
        return await self._matched(
            self._statements.assign_engine(job_id, owner=owner, engine_id=engine_id)
        )

    async def _ledgered(
        self,
        statement: ReturningUpdate[Any],
        draft: Callable[[JobRecord], LedgerEventDraft],
    ) -> JobRecord | None:
        """One write of a whole job row and its ledger event, in one transaction. None,
        and no event, when the write matched no row."""
        async with self._orm.transaction() as conn:
            row = (await conn.execute(statement)).mappings().first()
            if row is None:
                return None
            record = self._record(row)
            await self._events.append(conn, draft(record))
        return record

    async def _matched(self, statement: Update) -> bool:
        """One lease-guarded write in its own transaction: did it find the row?"""
        async with self._orm.transaction() as conn:
            return bool((await conn.execute(statement)).rowcount == 1)

    async def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None = None
    ) -> int:
        statement = self._statements.count_unsettled(
            project_id, cycle=cycle, phase=phase, exclude=exclude
        )
        async with self._orm.connect() as conn:
            return int(await conn.scalar(statement))

    async def queue_depth(self, project_id: UUID) -> Mapping[StoredJobState, int]:
        async with self._orm.connect() as conn:
            rows = (await conn.execute(self._statements.depth(project_id))).mappings().all()
        counts: dict[StoredJobState, int] = {state: 0 for state in JobState}
        for row in rows:
            counts[Job.JOB_STATE_PARSER.parse(str(row["state"]))] = int(row["count"])
        if self._telemetry is not None:
            self._telemetry.record_queue_depth(
                project_id, {str(getattr(state, "value", state)): n for state, n in counts.items()}
            )
        return counts

    async def get(self, job_id: UUID) -> JobRecord | None:
        async with self._orm.connect() as conn:
            row = (await conn.execute(self._statements.get(job_id))).mappings().first()
        return None if row is None else self._record(row)
