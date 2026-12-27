# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The composed RabbitMQ queue over the in-memory job rows and broker, with no server (#443)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from tests.fakes.dispatch_records import (
    FakeDispatchingJobRecords,
    FakeDispatchOutboxWriter,
    FakeDispatchRelay,
)
from tests.fakes.observability import RecordingLogger
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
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
from vibey.infrastructure.engine.repositories.rabbit_mq_job_repository import (
    RabbitMqJobRepository,
)
from vibey.infrastructure.engine.services.dispatch_publisher import DispatchPublisher
from vibey.infrastructure.engine.services.project_deliveries import ProjectDeliveries
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology

SETTINGS = QueueRabbitMqConfig(first_claim_wait_seconds=0, reconcile_interval_seconds=0)
NAMES = QueueNames("v")
LEASE = timedelta(seconds=30)
PROJECT = UUID("00000000-0000-4000-8000-000000000001")


class _Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class _Queue:
    def __init__(self, settings: QueueRabbitMqConfig = SETTINGS) -> None:
        self.broker, self.logger, clock = InMemoryAmqpClient(), RecordingLogger(), _Clock()
        topology = RabbitMqJobTopology(self.broker, NAMES, settings)
        writer = FakeDispatchOutboxWriter()
        self.records = FakeDispatchingJobRecords(writer=writer)
        publisher = DispatchPublisher(
            self.broker, NAMES, topology, WaitTierPlan(settings.wait_tiers_seconds), clock
        )
        self.relay = FakeDispatchRelay(publisher, writer, self.records)
        self.repo = RabbitMqJobRepository(
            records=self.records,
            relay=self.relay,
            deliveries=ProjectDeliveries(self.broker, topology, prefetch=10),
            policy=DispatchMissPolicy(),
            client=self.broker,
            names=NAMES,
            settings=settings,
            clock=clock,
            logger=self.logger,
        )

    async def send(self, body: bytes) -> None:
        await self.broker.publish(
            NAMES.jobs_exchange(), NAMES.project_key(PROJECT), body, AmqpProperties()
        )


def _request(key: str = "a") -> EnqueueRequest:
    return EnqueueRequest(
        project_id=PROJECT,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key=key,
        payload={},
    )


async def test_an_enqueued_job_is_delivered_claimed_and_acked() -> None:
    queue = _Queue()
    job = await queue.repo.enqueue(_request())

    claimed = await queue.repo.claim(PROJECT, owner="w1", lease=LEASE)

    assert claimed is not None and claimed.id == job.id
    assert await queue.repo.assign_engine(job.id, owner="w1", engine_id=EngineId.CLAUDELOOP)
    assert await queue.repo.heartbeat(job.id, owner="w1", lease=LEASE)
    assert await queue.repo.ack(job.id, owner="w1")
    settled = await queue.repo.get(job.id)
    assert settled is not None and settled.state is JobState.SUCCEEDED
    assert await queue.repo.claim(PROJECT, owner="w1", lease=LEASE) is None


async def test_the_fenced_writes_settle_the_held_delivery() -> None:
    queue = _Queue()
    (job,) = await queue.repo.enqueue_batch([_request()])
    assert await queue.repo.claim(PROJECT, owner="w1", lease=LEASE) is not None
    repo = queue.repo

    assert await repo.ack(job.id, owner="stranger") is False
    later = datetime.now(UTC) + timedelta(seconds=90)
    assert await repo.defer(job.id, owner="w1", retry_at=later, error={})
    assert await repo.park(job.id, owner="w1") is False
    assert await repo.nack(job.id, owner="w1", error={}) is False

    assert "queue.write_refused" in queue.logger.events()
    assert await repo.claimable_projects() == ()
    assert await repo.count_leased(PROJECT) == 0
    assert await repo.recover_leased(PROJECT) == 0
    assert await repo.grant_attempts(job.id, owner="w1", max_attempts=9) is False
    assert len(await repo.list_for_cycle(PROJECT, cycle=1, kind="build.implement")) == 1
    assert await repo.count_unsettled(PROJECT, cycle=1, phase=Phase.BUILD) == 1
    assert (await repo.queue_depth(PROJECT))[JobState.READY] == 1
    assert await repo.stop() == 0


async def test_the_first_claim_waits_for_the_buffer_and_finds_nothing() -> None:
    queue = _Queue()

    assert await queue.repo.claim(PROJECT, owner="w1", lease=LEASE) is None


async def test_missed_deliveries_are_dropped_or_dead_lettered() -> None:
    queue = _Queue()
    job = await queue.repo.enqueue(_request())
    codec = JobDispatch.job_dispatch_codec()
    stale = JobDispatch(job.id, PROJECT, 7, "build.implement", job.run_after)
    assert await queue.repo.claim(PROJECT, owner="w1", lease=LEASE) is not None
    for body in (b"junk", codec.to_bytes(replace(stale, project_id=uuid4()))):
        await queue.send(body)
    await queue.send(codec.to_bytes(stale))
    await queue.send(codec.to_bytes(replace(stale, dispatch_seq=1)))

    assert await queue.repo.claim(PROJECT, owner="w2", lease=LEASE) is None

    events = queue.logger.events()
    assert events.count("queue.malformed_dispatch") == 2
    assert events.count("queue.dispatch_missed") >= 2
    assert await queue.broker.queue_depth(NAMES.dead_queue()) == 2


async def test_a_redelay_that_cannot_publish_keeps_the_delivery() -> None:
    queue = _Queue()
    job = await queue.repo.enqueue(_request())
    assert await queue.repo.claim(PROJECT, owner="w1", lease=LEASE) is not None
    dispatch = JobDispatch(job.id, PROJECT, 1, "build.implement", job.run_after)
    await queue.send(JobDispatch.job_dispatch_codec().to_bytes(dispatch))
    queue.relay.fail_next = 1

    assert await queue.repo.claim(PROJECT, owner="w2", lease=LEASE) is None

    assert "queue.step_failed" in queue.logger.events()


async def test_a_leased_row_is_redelayed_until_its_lease_runs_out() -> None:
    queue = _Queue()
    job = await queue.repo.enqueue(_request())
    assert await queue.repo.claim(PROJECT, owner="w1", lease=LEASE) is not None
    dispatch = JobDispatch(job.id, PROJECT, 1, "build.implement", job.run_after)
    await queue.send(JobDispatch.job_dispatch_codec().to_bytes(dispatch))

    assert await queue.repo.claim(PROJECT, owner="w2", lease=LEASE) is None

    assert "queue.dispatch_missed" in queue.logger.events()


async def test_reap_parks_dead_letters_and_is_throttled() -> None:
    queue = _Queue()
    job = await queue.repo.enqueue(_request())
    body = JobDispatch.job_dispatch_codec().to_bytes(
        JobDispatch(job.id, PROJECT, 1, "build.implement", job.run_after)
    )
    for dead in (body, b"junk"):
        await queue.broker.publish(NAMES.dead_exchange(), "", dead, AmqpProperties())

    assert await queue.repo.reap() == 0

    parked = await queue.repo.get(job.id)
    assert parked is not None and parked.state is JobState.AWAITING_HUMAN
    (fields,) = [line.fields for line in queue.logger.lines if line.event == "queue.reconciled"]
    assert (fields["dead_parked"], fields["dead_malformed"]) == (1, 1)

    throttled = _Queue(QueueRabbitMqConfig())
    await throttled.repo.reap()
    await throttled.repo.reap()
    assert throttled.logger.events().count("queue.reconciled") == 1


async def test_one_failing_reconcile_step_does_not_stop_the_others() -> None:
    queue = _Queue(replace(SETTINGS, dead_drain_batch=1))

    async def fail(*args: object, **kwargs: object) -> int:
        raise ConnectionError("away")

    queue.records.reap = fail  # type: ignore[method-assign]
    queue.records.sweep_lost = fail  # type: ignore[method-assign]
    queue.relay.drain = fail  # type: ignore[method-assign]
    await queue.repo.reap()
    queue.broker.get = fail  # type: ignore[method-assign]
    await queue.repo.reap()

    steps = [
        line.fields["step"] for line in queue.logger.lines if line.event == "queue.step_failed"
    ]
    assert steps == ["reap", "sweep", "relay", "dead"] * 2


async def test_the_dead_drain_stops_at_its_batch() -> None:
    queue = _Queue(replace(SETTINGS, dead_drain_batch=1))
    await queue.repo.claim(PROJECT, owner="w1", lease=LEASE)
    for _ in range(2):
        await queue.broker.publish(NAMES.dead_exchange(), "", b"junk", AmqpProperties())

    await queue.repo.reap()

    assert await queue.broker.queue_depth(NAMES.dead_queue()) == 1
