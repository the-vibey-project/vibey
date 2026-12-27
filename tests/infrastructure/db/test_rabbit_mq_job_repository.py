# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The composed RabbitMQ queue over PostgreSQL and the in-memory broker (#363)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import asyncpg

from tests.fakes.observability import RecordingLogger
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.dispatch_miss_policy import DispatchMissPolicy
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.domain.engine.services.wait_tier_plan import WaitTierPlan
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.repositories.interfaces.rabbit_mq_job_repository_interface import (
    RabbitMqJobRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.rabbit_mq_job_repository import (
    RabbitMqJobRepository,
)
from vibey.infrastructure.engine.services.dispatch_publisher import DispatchPublisher
from vibey.infrastructure.engine.services.dispatch_relay import DispatchRelay
from vibey.infrastructure.engine.services.project_deliveries import ProjectDeliveries
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology

SETTINGS = QueueRabbitMqConfig(first_claim_wait_seconds=0, reconcile_interval_seconds=0)
NAMES = QueueNames("v")
LEASE = timedelta(seconds=30)


class _Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class _Handler:
    async def handle(self, job: object) -> Success:
        return Success()


def _queue(
    pool: asyncpg.Pool, settings: QueueRabbitMqConfig = SETTINGS
) -> tuple[RabbitMqJobRepository, InMemoryAmqpClient, RecordingLogger]:
    broker, logger, clock = InMemoryAmqpClient(), RecordingLogger(), _Clock()
    topology = RabbitMqJobTopology(broker, NAMES, settings)
    records = DispatchingJobRecords(pool, writer=DispatchOutboxWriter())
    publisher = DispatchPublisher(
        broker, NAMES, topology, WaitTierPlan(settings.wait_tiers_seconds), clock
    )
    repo = RabbitMqJobRepository(
        records=records,
        relay=DispatchRelay(pool, publisher, records, settings, logger),
        deliveries=ProjectDeliveries(broker, topology, prefetch=10),
        policy=DispatchMissPolicy(),
        client=broker,
        names=NAMES,
        settings=settings,
        clock=clock,
        logger=logger,
    )
    return repo, broker, logger


def _request(project_id: UUID, key: str = "a") -> EnqueueRequest:
    return EnqueueRequest(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key=key,
        payload={},
    )


async def test_the_worker_loop_runs_a_job_to_success(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo, broker, _ = _queue(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    loop = WorkerLoop(
        jobs=repo,
        gates=PostgresHumanGateRepository(migrated_pool),
        handler=_Handler(),  # type: ignore[arg-type]
        owner="w1",
    )

    assert await loop.run_once(project_id) is True
    assert await loop.run_once(project_id) is False

    settled = await repo.get(job.id)
    assert settled is not None and settled.state is JobState.SUCCEEDED
    assert await broker.queue_depth(NAMES.project_queue(project_id)) == 0
    assert isinstance(repo, RabbitMqJobRepositoryInterface)


async def test_the_fenced_writes_settle_the_held_delivery(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo, broker, logger = _queue(migrated_pool)
    (job,) = await repo.enqueue_batch([_request(project_id)])
    claimed = await repo.claim(project_id, owner="w1", lease=LEASE)
    assert claimed is not None

    assert await repo.heartbeat(job.id, owner="w1", lease=LEASE)
    assert await repo.ack(job.id, owner="stranger") is False
    later = datetime.now(UTC) + timedelta(seconds=90)
    assert await repo.defer(job.id, owner="w1", retry_at=later, error={})
    assert await repo.park(job.id, owner="w1") is False
    assert await repo.nack(job.id, owner="w1", error={}) is False
    assert "queue.write_refused" in [line.event for line in logger.lines]
    assert await repo.claimable_projects() == ()
    assert await repo.count_leased(project_id) == 0
    assert await repo.recover_leased(project_id) == 0
    assert await repo.grant_attempts(job.id, owner="w1", max_attempts=9) is False
    assert len(await repo.list_for_cycle(project_id, cycle=1, kind="build.implement")) == 1
    assert await repo.count_unsettled(project_id, cycle=1, phase=Phase.BUILD) == 1
    assert (await repo.queue_depth(project_id))[JobState.READY] == 1
    assert await repo.stop() == 0


async def test_missed_deliveries_are_dropped_delayed_or_dead_lettered(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo, broker, logger = _queue(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    codec = JobDispatch.job_dispatch_codec()
    stale = JobDispatch(job.id, project_id, 7, "build.implement", job.run_after)
    foreign = replace(stale, project_id=uuid4())
    assert await repo.claim(project_id, owner="w1", lease=LEASE) is not None
    for body in (b"junk", codec.to_bytes(foreign), codec.to_bytes(stale)):
        await broker.publish(
            NAMES.jobs_exchange(), NAMES.project_key(project_id), body, AmqpProperties()
        )
    await broker.publish(
        NAMES.jobs_exchange(),
        NAMES.project_key(project_id),
        codec.to_bytes(replace(stale, dispatch_seq=1)),
        AmqpProperties(),
    )
    assert (
        await repo.assign_engine(job.id, owner="stranger", engine_id=EngineId.CLAUDELOOP) is False
    )

    assert await repo.claim(project_id, owner="w2", lease=LEASE) is None

    events = [line.event for line in logger.lines]
    assert events.count("queue.malformed_dispatch") == 2
    assert events.count("queue.dispatch_missed") >= 2
    assert await broker.queue_depth(NAMES.dead_queue()) == 2


async def test_a_redelay_that_cannot_publish_keeps_the_delivery(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo, broker, logger = _queue(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    assert await repo.claim(project_id, owner="w1", lease=LEASE) is not None
    body = JobDispatch.job_dispatch_codec().to_bytes(
        JobDispatch(job.id, project_id, 1, "build.implement", job.run_after)
    )
    await broker.publish(
        NAMES.jobs_exchange(), NAMES.project_key(project_id), body, AmqpProperties()
    )

    async def refuse(dispatch: JobDispatch) -> None:
        raise ConnectionError("broker away")

    repo._relay.publish = refuse  # type: ignore[method-assign]
    assert await repo.claim(project_id, owner="w2", lease=LEASE) is None

    assert "queue.step_failed" in [line.event for line in logger.lines]


async def test_reap_parks_dead_letters_and_is_throttled(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo, broker, logger = _queue(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    body = JobDispatch.job_dispatch_codec().to_bytes(
        JobDispatch(job.id, project_id, 1, "build.implement", job.run_after)
    )
    for dead in (body, b"junk"):
        await broker.publish(NAMES.dead_exchange(), "", dead, AmqpProperties())

    assert await repo.reap() == 0

    parked = await repo.get(job.id)
    assert parked is not None and parked.state is JobState.AWAITING_HUMAN
    (fields,) = [line.fields for line in logger.lines if line.event == "queue.reconciled"]
    assert (fields["dead_parked"], fields["dead_malformed"]) == (1, 1)

    throttled, _, quiet = _queue(migrated_pool, QueueRabbitMqConfig())
    await throttled.reap()
    await throttled.reap()
    assert [line.event for line in quiet.lines].count("queue.reconciled") == 1


async def test_one_failing_reconcile_step_does_not_stop_the_others(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo, broker, logger = _queue(
        migrated_pool, replace(SETTINGS, dead_drain_batch=1, reconcile_interval_seconds=0)
    )

    async def fail(*args: object, **kwargs: object) -> int:
        raise ConnectionError("away")

    repo._records.reap = fail  # type: ignore[method-assign]
    repo._records.sweep_lost = fail  # type: ignore[method-assign]
    repo._relay.drain = fail  # type: ignore[method-assign]
    await repo.reap()
    broker.get = fail  # type: ignore[method-assign]
    await repo.reap()

    steps = [line.fields["step"] for line in logger.lines if line.event == "queue.step_failed"]
    assert steps == ["reap", "sweep", "relay", "dead"] * 2


async def test_the_dead_drain_stops_at_its_batch(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo, broker, _ = _queue(migrated_pool, replace(SETTINGS, dead_drain_batch=1))
    await repo.claim(project_id, owner="w1", lease=LEASE)
    for _ in range(2):
        await broker.publish(NAMES.dead_exchange(), "", b"junk", AmqpProperties())

    await repo.reap()

    assert await broker.queue_depth(NAMES.dead_queue()) == 1


async def test_a_defer_redelays_through_a_tier(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    repo, broker, _ = _queue(migrated_pool)
    job = await repo.enqueue(_request(project_id))
    assert await repo.claim(project_id, owner="w1", lease=LEASE) is not None
    retry_at = datetime.now(UTC) + timedelta(seconds=90)

    assert await repo.defer(job.id, owner="w1", retry_at=retry_at, error={})

    tier = WaitTierPlan(SETTINGS.wait_tiers_seconds).choose(timedelta(seconds=90))
    assert tier is not None
    assert await broker.queue_depth(NAMES.project_queue(project_id)) == 0
    assert await broker.queue_depth(NAMES.wait_queue(tier)) == 1
    # The tier's time passes: the row falls due and the broker returns the message.
    await migrated_pool.execute("UPDATE job SET run_after = now() WHERE id = $1", job.id)
    await broker.expire(NAMES.wait_queue(tier))
    again = await repo.claim(project_id, owner="w2", lease=LEASE)
    assert again is not None and again.id == job.id
