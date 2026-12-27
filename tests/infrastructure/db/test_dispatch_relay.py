# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The relay publishes what the outbox holds and stamps only what was confirmed (#360)."""

from datetime import UTC, datetime
from uuid import UUID

import asyncpg

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.services.dispatch_relay import DispatchRelay


class _Publisher:
    def __init__(self, *, refuse: bool = False) -> None:
        self.refuse = refuse
        self.published: list[JobDispatch] = []

    async def publish(self, dispatch: JobDispatch) -> None:
        if self.refuse:
            raise AmqpPublishError("nack")
        self.published.append(dispatch)


class _Logger:
    def debug(self, event: str, **kwargs: object) -> None:
        pass


async def _setup(pool: asyncpg.Pool, project_id: UUID, publisher: _Publisher):  # type: ignore[no-untyped-def]
    records = DispatchingJobRecords(pool, writer=DispatchOutboxWriter())
    job = await records.enqueue(
        EnqueueRequest(
            project_id=project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="a",
            payload={},
            run_after=datetime.now(UTC),
        )
    )
    relay = DispatchRelay(pool, publisher, records, QueueRabbitMqConfig(), _Logger())  # type: ignore[arg-type]
    return relay, job


async def _row(pool: asyncpg.Pool) -> tuple[str, int, object]:
    row = await pool.fetchrow(
        "SELECT o.status, o.attempt_count, j.dispatched_at FROM job_outbox o, job j"
    )
    return row["status"], row["attempt_count"], row["dispatched_at"]


async def test_drain_publishes_and_stamps(migrated_pool: asyncpg.Pool, project_id: UUID) -> None:
    publisher = _Publisher()
    relay, job = await _setup(migrated_pool, project_id, publisher)

    assert await relay.drain() == 1

    assert [(d.job_id, d.dispatch_seq) for d in publisher.published] == [(job.id, 1)]
    status, _, stamped = await _row(migrated_pool)
    assert status == "sent" and stamped is not None


async def test_a_refused_publish_returns_the_row_to_pending(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    relay, _ = await _setup(migrated_pool, project_id, _Publisher(refuse=True))

    assert await relay.drain() == 0

    assert await _row(migrated_pool) == ("pending", 1, None)


async def test_a_stale_sending_row_is_reclaimed_and_published(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    publisher = _Publisher()
    relay, _ = await _setup(migrated_pool, project_id, publisher)
    await migrated_pool.execute(
        "UPDATE job_outbox SET status = 'sending', claimed_at = now() - interval '1 hour'"
    )

    assert await relay.drain() == 1
    assert len(publisher.published) == 1
