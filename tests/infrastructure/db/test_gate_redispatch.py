# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The answer, the re-readied job and its outbox row commit together (#362)."""

from datetime import timedelta
from uuid import UUID

import asyncpg
import pytest

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)

LEASE = timedelta(seconds=30)


@pytest.mark.parametrize(("writer", "written"), [(DispatchOutboxWriter(), [1, 2]), (None, [1])])
async def test_an_answer_redispatches_only_with_a_writer(
    migrated_pool: asyncpg.Pool,
    project_id: UUID,
    writer: DispatchOutboxWriter | None,
    written: list[int],
) -> None:
    records = DispatchingJobRecords(migrated_pool, writer=DispatchOutboxWriter())
    gates = PostgresHumanGateRepository(migrated_pool, dispatch_writer=writer)
    job = await records.enqueue(
        EnqueueRequest(
            project_id=project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="a",
            payload={},
        )
    )
    assert await records.claim(project_id, owner="w1", lease=LEASE) is not None
    assert await records.park(job.id, owner="w1")
    gate = await gates.raise_gate(project_id, job.id, HumanGateRequest(kind="question", prompt="?"))

    await gates.answer(gate.gate_id, answer={"text": "go"}, answered_by="operator")

    rows = await migrated_pool.fetch(
        "SELECT (payload->>'dispatch_seq')::int AS seq FROM job_outbox ORDER BY created_at, id"
    )
    assert [row["seq"] for row in rows] == written


async def test_an_answer_for_a_job_that_moved_on_writes_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    records = DispatchingJobRecords(migrated_pool, writer=DispatchOutboxWriter())
    gates = PostgresHumanGateRepository(migrated_pool, dispatch_writer=DispatchOutboxWriter())
    job = await records.enqueue(
        EnqueueRequest(
            project_id=project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="a",
            payload={},
        )
    )
    gate = await gates.raise_gate(project_id, job.id, HumanGateRequest(kind="question", prompt="?"))

    await gates.answer(gate.gate_id, answer={"text": "go"}, answered_by="operator")

    assert await migrated_pool.fetchval("SELECT count(*) FROM job_outbox") == 1
