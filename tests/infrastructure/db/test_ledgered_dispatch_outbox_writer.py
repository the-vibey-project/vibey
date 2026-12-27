# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every RabbitMQ dispatch is a ledger event (#625)."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import asyncpg
import pytest

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import (
    DispatchOutboxWriter,
)
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.repositories.ledgered_dispatch_outbox_writer import (
    LedgeredDispatchOutboxWriter,
)


class _AlwaysInserts:
    async def write(self, conn: object, dispatch: JobDispatch, *, key_suffix: str = "") -> bool:
        return True


def _request(project_id: UUID) -> EnqueueRequest:
    return EnqueueRequest(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key="a",
        payload={},
    )


async def _dispatched(pool: asyncpg.Pool) -> list[str]:
    rows = await pool.fetch(
        "SELECT payload->>'key' AS key FROM event WHERE kind = 'JobDispatched' ORDER BY seq"
    )
    return [row["key"] for row in rows]


async def test_a_claimable_enqueue_ledgers_its_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    writer = LedgeredDispatchOutboxWriter(DispatchOutboxWriter())
    records = DispatchingJobRecords(migrated_pool, writer=writer)

    job = await records.enqueue(_request(project_id))

    assert await _dispatched(migrated_pool) == [f"dispatch:{job.id}:1"]


async def test_a_replayed_enqueue_ledgers_no_second_dispatch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    writer = LedgeredDispatchOutboxWriter(DispatchOutboxWriter())
    records = DispatchingJobRecords(migrated_pool, writer=writer)
    await records.enqueue(_request(project_id))

    await records.enqueue(_request(project_id))

    assert len(await _dispatched(migrated_pool)) == 1


async def test_a_duplicate_key_writes_and_ledgers_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    writer = LedgeredDispatchOutboxWriter(DispatchOutboxWriter())
    records = DispatchingJobRecords(migrated_pool, writer=writer)
    job = await records.enqueue(_request(project_id))
    again = JobDispatch(job.id, job.project_id, 1, job.kind, job.run_after)

    async with records._orm.transaction() as conn:
        assert await writer.write(conn, again) is False

    assert len(await _dispatched(migrated_pool)) == 1


async def test_a_dispatch_for_a_missing_job_is_refused(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    writer = LedgeredDispatchOutboxWriter(_AlwaysInserts())
    records = DispatchingJobRecords(migrated_pool, writer=writer)
    ghost = JobDispatch(uuid4(), project_id, 1, "build.implement", datetime.now(UTC))

    async with records._orm.transaction() as conn:
        with pytest.raises(LookupError, match="has no row"):
            await writer.write(conn, ghost)
