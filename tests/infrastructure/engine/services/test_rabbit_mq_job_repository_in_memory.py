# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The composed RabbitMQ queue with no service: fake rows, fake relay, in-memory broker (#363)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from tests.fakes.dispatch_records import (
    FakeDispatchingJobRecords,
    FakeDispatchOutboxWriter,
    FakeDispatchRelay,
)
from tests.fakes.observability import RecordingLogger
from tests.fakes.queue import FakeHumanGateRepository, InMemoryQueueStore
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.worker_loop import WorkerLoop
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.dispatch_miss_policy import DispatchMissPolicy
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.domain.engine.services.wait_tier_plan import WaitTierPlan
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
PROJECT = uuid4()


class _Clock:
    def __init__(self) -> None:
        self._ahead = timedelta()

    def now(self) -> datetime:
        return datetime.now(UTC) + self._ahead

    def advance(self, by: timedelta) -> None:
        self._ahead += by


class _Handler:
    async def handle(self, job: object) -> Success:
        return Success()


def _queue(  # type: ignore[no-untyped-def]
    records: FakeDispatchingJobRecords | None = None, broker: InMemoryAmqpClient | None = None
):
    """A worker's repository; given another's rows and broker, a restarted worker's."""
    clock = _Clock()
    broker = InMemoryAmqpClient() if broker is None else broker
    if records is None:
        records = FakeDispatchingJobRecords(
            writer=FakeDispatchOutboxWriter(), store=InMemoryQueueStore(clock=clock)
        )
    writer = records.writer
    topology = RabbitMqJobTopology(broker, NAMES, SETTINGS)
    publisher = DispatchPublisher(
        broker, NAMES, topology, WaitTierPlan(SETTINGS.wait_tiers_seconds), clock
    )
    repo = RabbitMqJobRepository(
        records=records,
        relay=FakeDispatchRelay(publisher, writer, records),
        deliveries=ProjectDeliveries(broker, topology, prefetch=10),
        policy=DispatchMissPolicy(),
        client=broker,
        names=NAMES,
        settings=SETTINGS,
        clock=clock,
        logger=RecordingLogger(),
    )
    return repo, records, broker, clock


def _request() -> EnqueueRequest:
    return EnqueueRequest(
        project_id=PROJECT,
        cycle=1,
        phase=Phase.BUILD,
        kind="build.implement",
        idempotency_key="a",
        payload={},
    )


async def _depth(broker: InMemoryAmqpClient, project: UUID = PROJECT) -> int:
    return await broker.queue_depth(NAMES.project_queue(project))


async def test_worker_loop_runs_a_job_end_to_end() -> None:
    repo, records, broker, _ = _queue()
    job = await repo.enqueue(_request())
    loop = WorkerLoop(
        jobs=repo,
        gates=FakeHumanGateRepository(store=records.store, dispatch_records=records),
        handler=_Handler(),  # type: ignore[arg-type]
        owner="w1",
    )

    assert await loop.run_once(PROJECT)

    assert records.store.jobs[job.id].state is JobState.SUCCEEDED
    assert await _depth(broker) == 0


async def test_park_holds_no_delivery_and_answer_redispatches() -> None:
    repo, records, broker, _ = _queue()
    gates = FakeHumanGateRepository(store=records.store, dispatch_records=records)
    job = await repo.enqueue(_request())
    assert await repo.claim(PROJECT, owner="w1", lease=LEASE) is not None

    assert await repo.park(job.id, owner="w1")

    assert await repo.stop() == 0  # nothing was still held
    gate = await gates.raise_gate(PROJECT, job.id, HumanGateRequest(kind="question", prompt="?"))
    await gates.answer(gate.gate_id, answer={"text": "go"}, answered_by="operator")
    restarted, _, _, _ = _queue(records, broker)
    await restarted.reap()
    again = await restarted.claim(PROJECT, owner="w2", lease=LEASE)
    assert again is not None and again.id == job.id


async def test_defer_redelays_through_a_tier() -> None:
    repo, records, broker, clock = _queue()
    job = await repo.enqueue(_request())
    assert await repo.claim(PROJECT, owner="w1", lease=LEASE) is not None
    delay = timedelta(seconds=90)

    assert await repo.defer(job.id, owner="w1", retry_at=clock.now() + delay, error={})

    tier = WaitTierPlan(SETTINGS.wait_tiers_seconds).choose(delay)
    assert tier is not None
    assert (await _depth(broker), await broker.queue_depth(NAMES.wait_queue(tier))) == (0, 1)
    clock.advance(delay)
    await broker.expire(NAMES.wait_queue(tier))
    again = await repo.claim(PROJECT, owner="w2", lease=LEASE)
    assert again is not None and again.id == job.id
