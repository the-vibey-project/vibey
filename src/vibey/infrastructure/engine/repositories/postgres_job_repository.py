# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from uuid import UUID

import asyncpg

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reap_thresholds import (
    ReapThresholds,
)
from vibey.domain.engine.services.job import Job, StoredJobState
from vibey.infrastructure.engine.repositories.interfaces.postgres_job_repository_interface import (
    PostgresJobRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.postgres_queue_reap_store import (
    PostgresQueueReapStore,
)
from vibey.infrastructure.engine.repositories.queue_reap_store_support import QueueReapStoreSupport


class PostgresJobRepository(PostgresJobRepositoryInterface):
    def __init__(
        self,
        pool: asyncpg.Pool,
        *,
        reap_thresholds: ReapThresholds = QueueReapStoreSupport.DEFAULT_THRESHOLDS,
        telemetry: RepositoryTelemetryInterface | None = None,
    ) -> None:
        self._pool = pool
        # Reports each committed transition (`[telemetry.otlp]`); None reports nothing.
        self._telemetry = telemetry
        # `reap` is the queue reaper's lease reap (ADR-0056): bounded by each job's
        # attempts, and recorded on the ledger in the same transaction as each move.
        self._reaper = PostgresQueueReapStore(pool, thresholds=reap_thresholds)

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
        async with self._pool.acquire() as conn, conn.transaction():
            record = await self._enqueue_on(conn, request, {})
        self._transition(record.project_id, "enqueued")
        return record

    async def enqueue_batch(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]:
        # One transaction for the lot: an exception part-way through -- a
        # key that resolves to nothing, a constraint, a dropped connection,
        # a killed worker -- rolls back every row the batch already wrote.
        async with self._pool.acquire() as conn, conn.transaction():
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

    async def _enqueue_on(
        self,
        conn: asyncpg.Connection,
        request: EnqueueRequest,
        enqueued: Mapping[tuple[UUID, str], UUID],
    ) -> JobRecord:
        """One enqueue inside the caller's transaction. `enqueued` holds the
        ids this transaction has already made, so `depends_on_keys` can name
        a job that is not visible outside it yet."""
        depends_on = [*request.depends_on]
        for key in request.depends_on_keys:
            depends_on.append(await self._job_id(conn, request.project_id, key, enqueued))

        row = await conn.fetchrow(
            """
            INSERT INTO job (
                project_id, cycle, phase, kind, work_item_id,
                payload, requirement, idempotency_key, max_attempts, run_after
            ) VALUES (
                $1, $2, $3, $4, $5, $6::jsonb, $7::jsonb, $8, $9,
                COALESCE($10, now())
            )
            ON CONFLICT (project_id, idempotency_key) DO NOTHING
            RETURNING *
            """,
            request.project_id,
            request.cycle,
            request.phase.value,
            request.kind,
            request.work_item_id,
            json.dumps(dict(request.payload)),
            json.dumps(dict(request.requirement)),
            request.idempotency_key,
            request.max_attempts,
            request.run_after,
        )

        if row is None:
            row = await conn.fetchrow(
                "SELECT * FROM job WHERE project_id = $1 AND idempotency_key = $2",
                request.project_id,
                request.idempotency_key,
            )
            if row is None:
                raise LookupError(
                    "enqueue: conflicting idempotency key but no existing row found "
                    f"(project_id={request.project_id}, key={request.idempotency_key!r})"
                )
            return JobRepositorySupport.strict_job_rows().to_record(row)

        job_id = row["id"]
        for dep_id in depends_on:
            await conn.execute(
                """
                INSERT INTO job_dependency (job_id, depends_on_job_id)
                VALUES ($1, $2)
                ON CONFLICT DO NOTHING
                """,
                job_id,
                dep_id,
            )

        # NOTIFY's payload cannot be a bind parameter; project_id is a
        # UUID we generated/validated ourselves, never free text. Inside a
        # transaction it is delivered at commit (and a rolled-back batch
        # announces nothing), with duplicates in one transaction folded.
        await conn.execute(f"NOTIFY vibey_job_ready, '{request.project_id}'")
        return JobRepositorySupport.strict_job_rows().to_record(row)

    async def _job_id(
        self,
        conn: asyncpg.Connection,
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
        existing: UUID | None = await conn.fetchval(
            "SELECT id FROM job WHERE project_id = $1 AND idempotency_key = $2",
            project_id,
            key,
        )
        if existing is None:
            raise LookupError(
                f"enqueue: depends_on_keys names {key!r}, which is neither an earlier "
                f"request of this batch nor an enqueued job (project_id={project_id})"
            )
        return existing

    async def list_for_cycle(
        self, project_id: UUID, *, cycle: int, kind: str
    ) -> tuple[JobRecord, ...]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM job
                WHERE project_id = $1 AND cycle = $2 AND kind = $3
                ORDER BY created_at ASC, id ASC
                """,
                project_id,
                cycle,
                kind,
            )
            return tuple(JobRepositorySupport.strict_job_rows().to_record(row) for row in rows)

    async def claim(self, project_id: UUID, *, owner: str, lease: timedelta) -> JobRecord | None:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                f"""
                UPDATE job SET
                    state            = 'leased',
                    lease_owner      = $2,
                    lease_expires_at = now() + $3::interval,
                    attempts         = attempts + 1,
                    updated_at       = now()
                WHERE id = (
                    SELECT j.id FROM job j
                    WHERE j.project_id = $4 AND {JobRepositorySupport._CLAIMABLE}
                    ORDER BY {JobRepositorySupport._CLAIM_ORDER}
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                )
                RETURNING *
                """,  # nosec B608 -- module constants only; every value is a bind parameter
                list(JobRepositorySupport.KNOWN_PHASES),
                owner,
                lease,
                project_id,
            )
        if row is None:
            return None
        self._transition(project_id, "claimed")
        return JobRepositorySupport.strict_job_rows().to_record(row)

    async def claimable_projects(self) -> tuple[UUID, ...]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                f"""
                SELECT j.project_id FROM (
                    SELECT DISTINCT ON (j.project_id)
                           j.project_id, j.bump_seq, j.priority, j.run_after, j.id
                    FROM job j
                    WHERE {JobRepositorySupport._CLAIMABLE}
                    ORDER BY j.project_id, {JobRepositorySupport._CLAIM_ORDER}
                ) j
                ORDER BY {JobRepositorySupport._CLAIM_ORDER}
                """,  # nosec B608 -- module constants only; every value is a bind parameter
                list(JobRepositorySupport.KNOWN_PHASES),
            )
            return tuple(row["project_id"] for row in rows)

    async def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> bool:
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE job SET lease_expires_at = now() + $2::interval
                WHERE id = $1 AND lease_owner = $3 AND state = 'leased'
                """,
                job_id,
                lease,
                owner,
            )
            return JobRepositorySupport._rowcount(result) == 1

    async def ack(self, job_id: UUID, *, owner: str) -> bool:
        async with self._pool.acquire() as conn:
            project = await conn.fetchval(
                """
                UPDATE job SET
                    state = 'succeeded', lease_owner = NULL,
                    lease_expires_at = NULL, updated_at = now()
                WHERE id = $1 AND lease_owner = $2
                RETURNING project_id
                """,
                job_id,
                owner,
            )
        return self._moved(project, "acked")

    async def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> bool:
        async with self._pool.acquire() as conn:
            project = await conn.fetchval(
                """
                UPDATE job SET
                    state = (CASE WHEN attempts >= max_attempts
                             THEN 'failed' ELSE 'ready' END)::job_state,
                    lease_owner      = NULL,
                    lease_expires_at = NULL,
                    run_after        = now() + (least(power(2, attempts) * interval '2 seconds',
                                                      interval '15 minutes') * random()),
                    last_error       = $3::jsonb,
                    updated_at       = now()
                WHERE id = $1 AND lease_owner = $2
                RETURNING project_id
                """,
                job_id,
                owner,
                json.dumps(dict(error)),
            )
        return self._moved(project, "nacked")

    async def park(self, job_id: UUID, *, owner: str) -> bool:
        async with self._pool.acquire() as conn:
            project = await conn.fetchval(
                """
                UPDATE job SET
                    state = 'awaiting_human', lease_owner = NULL,
                    lease_expires_at = NULL,
                    attempts = greatest(attempts - 1, 0),
                    updated_at = now()
                WHERE id = $1 AND lease_owner = $2
                RETURNING project_id
                """,
                job_id,
                owner,
            )
        return self._moved(project, "parked")

    async def grant_attempts(self, job_id: UUID, *, owner: str, max_attempts: int) -> bool:
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE job SET max_attempts = $3, updated_at = now()
                WHERE id = $1 AND lease_owner = $2 AND max_attempts < $3
                """,
                job_id,
                owner,
                max_attempts,
            )
            return JobRepositorySupport._rowcount(result) == 1

    async def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
    ) -> bool:
        async with self._pool.acquire() as conn:
            project = await conn.fetchval(
                """
                UPDATE job SET
                    state = 'ready', lease_owner = NULL, lease_expires_at = NULL,
                    attempts = greatest(attempts - 1, 0), run_after = $3,
                    last_error = $4::jsonb, updated_at = now()
                WHERE id = $1 AND lease_owner = $2 AND state = 'leased'
                RETURNING project_id
                """,
                job_id,
                owner,
                retry_at,
                json.dumps(dict(error)),
            )
        return self._moved(project, "deferred")

    async def reap(self) -> int:
        """Every expired lease: requeued while attempts remain, parked with a
        `delivery_exhausted` gate once they are spent, each with its `QueueReaped` event.
        The count is of reaps that were written, never of rows that were merely seen."""
        reaped = len(await self._reaper.reap_leases())
        if self._telemetry is not None:
            self._telemetry.record_leases_reaped(reaped)
        return reaped

    async def recover_leased(self, project_id: UUID | None) -> int:
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE job SET state = 'ready', lease_owner = NULL, lease_expires_at = NULL,
                    assigned_engine = NULL, run_after = greatest(run_after, now()),
                    updated_at = now()
                WHERE state = 'leased' AND ($1::uuid IS NULL OR project_id = $1)
                """,
                project_id,
            )
            return JobRepositorySupport._rowcount(result)

    async def count_leased(self, project_id: UUID | None) -> int:
        async with self._pool.acquire() as conn:
            count = await conn.fetchval(
                "SELECT count(*) FROM job "
                "WHERE state = 'leased' AND ($1::uuid IS NULL OR project_id = $1)",
                project_id,
            )
            return int(count)

    async def assign_engine(self, job_id: UUID, *, owner: str, engine_id: EngineId) -> bool:
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE job SET assigned_engine = $3, updated_at = now()
                WHERE id = $1 AND lease_owner = $2 AND state = 'leased'
                """,
                job_id,
                owner,
                engine_id.value,
            )
            return JobRepositorySupport._rowcount(result) == 1

    async def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None = None
    ) -> int:
        async with self._pool.acquire() as conn:
            count = await conn.fetchval(
                """
                SELECT count(*) FROM job
                WHERE project_id = $1 AND cycle = $2 AND phase = $3
                  AND state NOT IN ('succeeded', 'failed', 'cancelled')
                  AND ($4::uuid IS NULL OR id <> $4)
                """,
                project_id,
                cycle,
                phase.value,
                exclude,
            )
            return int(count)

    async def queue_depth(self, project_id: UUID) -> Mapping[StoredJobState, int]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT state, count(*) as count FROM job WHERE project_id = $1 GROUP BY state",
                project_id,
            )
            counts: dict[StoredJobState, int] = {state: 0 for state in JobState}
            for row in rows:
                counts[Job.JOB_STATE_PARSER.parse(str(row["state"]))] = int(row["count"])
        if self._telemetry is not None:
            self._telemetry.record_queue_depth(
                project_id, {str(getattr(state, "value", state)): n for state, n in counts.items()}
            )
        return counts

    async def get(self, job_id: UUID) -> JobRecord | None:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM job WHERE id = $1", job_id)
            return (
                JobRepositorySupport.strict_job_rows().to_record(row) if row is not None else None
            )
