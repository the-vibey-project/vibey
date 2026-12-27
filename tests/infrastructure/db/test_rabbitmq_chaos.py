# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The chaos twin of `test_chaos.py` for the RabbitMQ backend (ADR-0044 section 16).

The protected chaos test abandons leases; here the consumers die. Eight workers, each with its
own connection, deliveries and repository over one PostgreSQL and one real broker, and a
worker that "crashes" closes its connection without settling, so the broker hands its delivery
to someone else. The tally has the same shape: no commit lost, none made twice.
Set `VIBEY_TEST_AMQP_URL`; without it the test is skipped.
"""

import asyncio
import contextlib
import os
import random
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import asyncpg
import pytest

from tests.fakes.observability import RecordingLogger
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.dispatch_miss_policy import DispatchMissPolicy
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.domain.engine.services.wait_tier_plan import WaitTierPlan
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.repositories.rabbit_mq_job_repository import (
    RabbitMqJobRepository,
)
from vibey.infrastructure.engine.services.dispatch_publisher import DispatchPublisher
from vibey.infrastructure.engine.services.dispatch_relay import DispatchRelay
from vibey.infrastructure.engine.services.project_deliveries import ProjectDeliveries
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology

URL = os.environ.get("VIBEY_TEST_AMQP_URL", "")
JOB_COUNT = 300
WORKER_COUNT = 8
LEASE = timedelta(milliseconds=500)
CRASH_PROBABILITY = 0.2
TEST_TIMEOUT_SECONDS = 90.0

pytestmark = [
    pytest.mark.slow,
    pytest.mark.integration,
    pytest.mark.skipif(not URL, reason="set VIBEY_TEST_AMQP_URL to run against a real RabbitMQ"),
]


class _Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class _Node:
    """One worker process: its own connection, deliveries and repository."""

    def __init__(
        self, pool: asyncpg.Pool, names: QueueNames, settings: QueueRabbitMqConfig
    ) -> None:
        self.client = AmqpClient(AmqpSettings(url=URL))
        records = DispatchingJobRecords(pool, writer=DispatchOutboxWriter())
        topology = RabbitMqJobTopology(self.client, names, settings)
        publisher = DispatchPublisher(
            self.client, names, topology, WaitTierPlan(settings.wait_tiers_seconds), _Clock()
        )
        logger = RecordingLogger()
        self.repo = RabbitMqJobRepository(
            records=records,
            relay=DispatchRelay(pool, publisher, records, settings, logger),
            deliveries=ProjectDeliveries(self.client, topology, prefetch=1),
            policy=DispatchMissPolicy(),
            client=self.client,
            names=names,
            settings=settings,
            clock=_Clock(),
            logger=logger,
        )

    async def start(self) -> "_Node":
        await self.client.connect()
        return self


async def test_chaos_with_consumers_killed_loses_and_doubles_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    names = QueueNames(f"chaos{uuid4().hex[:10]}")
    settings = QueueRabbitMqConfig(
        wait_tiers_seconds=(1,), first_claim_wait_seconds=0.1, reconcile_interval_seconds=0
    )
    producer = await _Node(migrated_pool, names, settings).start()
    job_ids: set[UUID] = set()
    for i in range(JOB_COUNT):
        job = await producer.repo.enqueue(
            EnqueueRequest(
                project_id=project_id,
                cycle=1,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key=f"chaos-{i}",
                payload={"i": i},
                max_attempts=1000,
            )
        )
        job_ids.add(job.id)

    executions: list[UUID] = []
    commits: list[UUID] = []
    refused: list[UUID] = []
    crashes = 0
    stop = asyncio.Event()
    rng = random.Random(1234)

    async def worker(name: str) -> None:
        nonlocal crashes
        node = await _Node(migrated_pool, names, settings).start()
        try:
            while not stop.is_set():
                job = await node.repo.claim(project_id, owner=name, lease=LEASE)
                if job is None:
                    await asyncio.sleep(0.01)
                    continue
                if rng.random() < CRASH_PROBABILITY:
                    crashes += 1
                    await node.client.close()  # killed: nothing settled, nothing said
                    node = await _Node(migrated_pool, names, settings).start()
                    continue
                executions.append(job.id)
                if await node.repo.ack(job.id, owner=name):
                    commits.append(job.id)
                else:
                    refused.append(job.id)
        finally:
            await node.repo.stop()
            await node.client.close()

    async def reaper() -> None:
        while not stop.is_set():
            await producer.repo.reap()
            await asyncio.sleep(0.05)

    async def wait_until_all_terminal() -> None:
        while await migrated_pool.fetchval(
            "SELECT count(*) FROM job WHERE project_id = $1 "
            "AND state NOT IN ('succeeded', 'failed')",
            project_id,
        ):
            await asyncio.sleep(0.05)

    tasks = [asyncio.ensure_future(worker(f"worker-{i}")) for i in range(WORKER_COUNT)]
    tasks.append(asyncio.ensure_future(reaper()))
    try:
        try:
            await asyncio.wait_for(wait_until_all_terminal(), timeout=TEST_TIMEOUT_SECONDS)
        finally:
            stop.set()
            _, pending = await asyncio.wait(tasks, timeout=10)
            for task in pending:
                task.cancel()
            outcomes = await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        with contextlib.suppress(Exception):
            for queue in (names.project_queue(project_id), names.wait_queue(1), names.dead_queue()):
                await producer.client.delete_queue(queue)
            for exchange in (names.jobs_exchange(), names.wait_exchange(), names.dead_exchange()):
                await producer.client.delete_exchange(exchange)
        await producer.client.close()

    crashed = [o for o in outcomes if isinstance(o, BaseException)]
    assert not crashed, f"a worker or the reaper raised: {crashed!r}"
    tally = (
        f"{len(executions)} raw executions = {len(commits)} committed"
        f" + {len(refused)} stale acks refused, after {crashes} consumers killed"
    )
    print(f"chaos tally: {tally}")
    assert crashes > 0, tally
    assert len(executions) == len(commits) + len(refused), f"an ack went untallied: {tally}"
    assert len(commits) == len(set(commits)), f"a job committed twice: {tally}"
    assert not job_ids - set(commits), f"a job never committed: {tally}"
    states = await migrated_pool.fetch(
        "SELECT state, count(*) AS n FROM job WHERE project_id = $1 GROUP BY state", project_id
    )
    assert {row["state"]: row["n"] for row in states} == {JobState.SUCCEEDED.value: JOB_COUNT}
