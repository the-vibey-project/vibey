# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One contract for the job queue's backends and their in-memory fakes (ADR-0044 section 16).

``fake`` and ``rabbitmq-fake`` need no service and run in the default tier. ``postgres`` and
``rabbitmq-memory`` (the in-memory broker over PostgreSQL rows) are integration, and
``rabbitmq`` is the same over a real broker, skipped unless ``VIBEY_TEST_AMQP_URL`` is set.
The SQL-only behaviour (claim order, ownership guards) stays in
``test_job_repository_contract.py``; this holds what every backend must answer alike.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio

from tests.contracts.conftest import NewProject
from tests.fakes.dispatch_records import (
    FakeDispatchingJobRecords,
    FakeDispatchOutboxWriter,
    FakeDispatchRelay,
)
from tests.fakes.observability import RecordingLogger
from tests.fakes.queue import FakeHumanGateRepository, FakeJobRepository, InMemoryQueueStore
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.human_gate_repository_interface import (
    HumanGateRepositoryInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.domain.engine.models.dependency_removal_refused import (
    DependencyRemovalRefused,
)
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.dispatch_miss_policy import DispatchMissPolicy
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.domain.engine.services.wait_tier_plan import WaitTierPlan
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatching_job_records import (
    DispatchingJobRecords,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.rabbit_mq_job_repository import (
    RabbitMqJobRepository,
)
from vibey.infrastructure.engine.services.dispatch_publisher import DispatchPublisher
from vibey.infrastructure.engine.services.dispatch_relay import DispatchRelay
from vibey.infrastructure.engine.services.project_deliveries import ProjectDeliveries
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology

LIVE = timedelta(hours=1)
LAPSED = timedelta(seconds=-1)
DELIVERY_LIMIT = 2


class QueueHarness:
    """One backend: its repository and gates, and the moves only a broker needs."""

    def __init__(
        self,
        repo: JobRepositoryInterface,
        gates: HumanGateRepositoryInterface,
        new_project: Callable[[], Awaitable[UUID]],
        *,
        settle: Callable[[], Awaitable[None]] | None = None,
        abandon: Callable[["QueueHarness", UUID], Awaitable[None]] | None = None,
        patience: int = 1,
    ) -> None:
        self.repo = repo
        self.gates = gates
        self.new_project = new_project
        self._settle = settle
        self._abandon = abandon
        # How many times a claim that must succeed is tried: a real broker delivers later.
        self._patience = patience

    async def settle(self) -> None:
        if self._settle is not None:
            await self._settle()

    async def claim(
        self, project_id: UUID, owner: str = "w1", lease: timedelta = LIVE
    ) -> JobRecord:
        for _ in range(self._patience):
            job = await self.repo.claim(project_id, owner=owner, lease=lease)
            if job is not None:
                return job
            await asyncio.sleep(0.05)
        raise AssertionError(f"nothing claimable for {owner}")

    async def abandon_every_delivery(self, project_id: UUID) -> None:
        """Every consumer handed the project's one job dies, until the backend gives up."""
        if self._abandon is None:
            # A queue without a broker counts claims: one, and it lapses.
            await self.claim(project_id, lease=LAPSED)
            await self.repo.reap()
            return
        await self._abandon(self, project_id)


def _fake(store: InMemoryQueueStore) -> QueueHarness:
    async def new_project() -> UUID:
        return uuid4()

    return QueueHarness(
        FakeJobRepository(store=store), FakeHumanGateRepository(store=store), new_project
    )


def _rabbit(
    client: AmqpClientInterface,
    records: object,
    relay: object,
    gates: HumanGateRepositoryInterface,
    topology: RabbitMqJobTopology,
    names: QueueNames,
    settings: QueueRabbitMqConfig,
    logger: RecordingLogger,
    new_project: Callable[[], Awaitable[UUID]],
    *,
    settle: Callable[[], Awaitable[None]],
    another: Callable[[], Awaitable[AmqpClientInterface]],
    patience: int = 1,
) -> QueueHarness:
    repo = RabbitMqJobRepository(
        records=records,  # type: ignore[arg-type]
        relay=relay,  # type: ignore[arg-type]
        deliveries=ProjectDeliveries(client, topology, prefetch=10),
        policy=DispatchMissPolicy(),
        client=client,
        names=names,
        settings=settings,
        clock=_Clock(),
        logger=logger,
    )

    async def abandon(harness: QueueHarness, project_id: UUID) -> None:
        queue = names.project_queue(project_id)
        await harness.settle()  # the dispatch is on the queue before anyone takes it
        for _ in range(DELIVERY_LIMIT + 1):
            consumer = await another()
            for _ in range(patience):
                if await consumer.get(queue) is not None:
                    break
                await asyncio.sleep(0.05)
            await consumer.close()  # the consumer dies holding it
        await another()  # the survivor reconciles (the in-memory broker is one client)
        for _ in range(patience):
            await harness.repo.reap()
            if any(
                line.fields["dead_parked"] for line in logger.lines if "dead_parked" in line.fields
            ):
                return
            await asyncio.sleep(0.05)

    return QueueHarness(repo, gates, new_project, settle=settle, abandon=abandon, patience=patience)


class _Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


async def _expire(broker: InMemoryAmqpClient, names: QueueNames, tiers: tuple[int, ...]) -> None:
    for tier in tiers:
        if await broker.queue_depth(names.wait_queue(tier)):
            await broker.expire(names.wait_queue(tier))


def _rabbit_fake() -> QueueHarness:
    settings = QueueRabbitMqConfig(
        delivery_limit=DELIVERY_LIMIT, first_claim_wait_seconds=0, reconcile_interval_seconds=0
    )
    names, broker, logger = QueueNames("v"), InMemoryAmqpClient(), RecordingLogger()
    store = InMemoryQueueStore()
    records = FakeDispatchingJobRecords(writer=FakeDispatchOutboxWriter(), store=store)
    topology = RabbitMqJobTopology(broker, names, settings)
    publisher = DispatchPublisher(
        broker, names, topology, WaitTierPlan(settings.wait_tiers_seconds), _Clock()
    )
    relay = FakeDispatchRelay(publisher, records.writer, records)

    async def settle() -> None:
        await relay.drain()
        await _expire(broker, names, settings.wait_tiers_seconds)

    async def new_project() -> UUID:
        return uuid4()

    async def another() -> AmqpClientInterface:
        await broker.connect()
        return broker

    return _rabbit(
        broker,
        records,
        relay,
        FakeHumanGateRepository(store=store, dispatch_records=records),
        topology,
        names,
        settings,
        logger,
        new_project,
        settle=settle,
        another=another,
    )


@pytest.fixture
def queue_database(request: pytest.FixtureRequest) -> object:
    """PostgreSQL for the backends that keep rows in it, requested from a sync fixture:
    `getfixturevalue` cannot start an async fixture from inside a running one."""
    backend = request.node.callspec.params["queue"]
    if backend in ("fake", "rabbitmq-fake"):
        return None
    if backend == "rabbitmq" and not os.environ.get("VIBEY_TEST_AMQP_URL"):
        pytest.skip("VIBEY_TEST_AMQP_URL is not set")
    return request.getfixturevalue("migrated_pool")


@pytest_asyncio.fixture(
    params=[
        "fake",
        "rabbitmq-fake",
        "postgres",
        "rabbitmq-memory",
        "rabbitmq",
    ]
)
async def queue(request: pytest.FixtureRequest, queue_database: Any) -> AsyncIterator[QueueHarness]:
    backend: str = request.param
    if backend == "fake":
        yield _fake(InMemoryQueueStore())
        return
    if backend == "rabbitmq-fake":
        yield _rabbit_fake()
        await asyncio.sleep(0)
        return
    url = os.environ.get("VIBEY_TEST_AMQP_URL", "")
    pool = queue_database
    new_project = NewProject(pool)
    if backend == "postgres":
        yield QueueHarness(
            PostgresJobRepository(pool), PostgresHumanGateRepository(pool), new_project
        )
        return

    real = backend == "rabbitmq"
    settings = QueueRabbitMqConfig(
        delivery_limit=DELIVERY_LIMIT,
        wait_tiers_seconds=(1,) if real else QueueRabbitMqConfig().wait_tiers_seconds,
        first_claim_wait_seconds=1 if real else 0,
        reconcile_interval_seconds=0,
    )
    names = QueueNames(f"t{uuid4().hex[:10]}")
    clients: list[AmqpClientInterface] = []
    broker = None if real else InMemoryAmqpClient()

    async def another() -> AmqpClientInterface:
        if broker is not None:
            await broker.connect()
            return broker
        clients.append(AmqpClient(AmqpSettings(url=url)))
        await clients[-1].connect()
        return clients[-1]

    client = await another()
    logger = RecordingLogger()
    topology = RabbitMqJobTopology(client, names, settings)
    writer = DispatchOutboxWriter()
    records = DispatchingJobRecords(pool, writer=writer)
    publisher = DispatchPublisher(
        client, names, topology, WaitTierPlan(settings.wait_tiers_seconds), _Clock()
    )
    relay = DispatchRelay(pool, publisher, records, settings, logger)

    async def settle() -> None:
        await relay.drain()
        # A real broker expires its one wait tier by itself, and `claim` waits it out.
        if broker is not None:
            await _expire(broker, names, settings.wait_tiers_seconds)

    projects: list[UUID] = []

    async def tracked_project() -> UUID:
        projects.append(await new_project())
        return projects[-1]

    harness = _rabbit(
        client,
        records,
        relay,
        PostgresHumanGateRepository(pool, dispatch_writer=writer),
        topology,
        names,
        settings,
        logger,
        tracked_project,
        settle=settle,
        another=another,
        patience=40 if real else 1,
    )
    try:
        yield harness
    finally:
        await harness.repo.stop()  # type: ignore[attr-defined]
        if real:
            for queue_name in (
                *(names.project_queue(project) for project in projects),
                *(names.wait_queue(tier) for tier in settings.wait_tiers_seconds),
                names.dead_queue(),
            ):
                await client.delete_queue(queue_name)
            for exchange in (names.jobs_exchange(), names.wait_exchange(), names.dead_exchange()):
                await client.delete_exchange(exchange)
        for opened in clients:
            await opened.close()


@pytest_asyncio.fixture
async def project(queue: QueueHarness) -> UUID:
    return await queue.new_project()


def _request(project_id: UUID, key: str = "a", **overrides: object) -> EnqueueRequest:
    fields: dict[str, object] = {
        "project_id": project_id,
        "cycle": 1,
        "phase": Phase.BUILD,
        "kind": "build.implement",
        "idempotency_key": key,
    }
    return EnqueueRequest(**{**fields, **overrides})  # type: ignore[arg-type]


async def _state(queue: QueueHarness, job_id: UUID) -> JobState:
    job = await queue.repo.get(job_id)
    assert job is not None
    return job.state


async def test_enqueue_is_idempotent(queue: QueueHarness, project: UUID) -> None:
    first = await queue.repo.enqueue(_request(project))
    again = await queue.repo.enqueue(_request(project))

    assert again.id == first.id
    assert (await queue.repo.queue_depth(project))[JobState.READY] == 1


async def test_an_empty_queue_claims_nothing(queue: QueueHarness, project: UUID) -> None:
    assert await queue.repo.claim(project, owner="w1", lease=LIVE) is None


async def test_a_dependency_blocks_the_claim_until_it_succeeds(
    queue: QueueHarness, project: UUID
) -> None:
    first = await queue.repo.enqueue(_request(project, "first"))
    second = await queue.repo.enqueue(_request(project, "second", depends_on=(first.id,)))
    await queue.settle()
    assert (await queue.claim(project)).id == first.id
    assert await queue.repo.claim(project, owner="w2", lease=LIVE) is None

    assert await queue.repo.ack(first.id, owner="w1")
    await queue.settle()

    assert (await queue.claim(project, "w2")).id == second.id


async def test_a_future_run_after_blocks_the_claim(queue: QueueHarness, project: UUID) -> None:
    await queue.repo.enqueue(_request(project, run_after=datetime.now(UTC) + LIVE))
    await queue.settle()

    assert await queue.repo.claim(project, owner="w1", lease=LIVE) is None


async def test_ack_is_fenced_on_the_owner(queue: QueueHarness, project: UUID) -> None:
    job = await queue.repo.enqueue(_request(project))
    await queue.claim(project)

    assert await queue.repo.ack(job.id, owner="w2") is False
    assert await queue.repo.ack(job.id, owner="w1") is True
    assert await _state(queue, job.id) is JobState.SUCCEEDED


async def test_a_defer_to_now_is_claimable_again(queue: QueueHarness, project: UUID) -> None:
    job = await queue.repo.enqueue(_request(project))
    await queue.claim(project)

    assert await queue.repo.defer(job.id, owner="w1", retry_at=datetime.now(UTC), error={})
    await queue.settle()

    again = await queue.claim(project, "w2")
    assert (again.id, again.attempts) == (job.id, 1)


async def test_a_parked_job_waits_for_its_answer(queue: QueueHarness, project: UUID) -> None:
    job = await queue.repo.enqueue(_request(project))
    await queue.claim(project)
    assert await queue.repo.park(job.id, owner="w1")
    await queue.settle()
    assert await queue.repo.claim(project, owner="w2", lease=LIVE) is None

    gate = await queue.gates.raise_gate(
        project, job.id, HumanGateRequest(kind="question", prompt="?")
    )
    await queue.gates.answer(gate.gate_id, answer={"text": "go"}, answered_by="operator")
    await queue.repo.reap()
    await queue.settle()

    assert (await queue.claim(project, "w2")).id == job.id


async def test_an_expired_lease_is_claimable_after_a_reap(
    queue: QueueHarness, project: UUID
) -> None:
    job = await queue.repo.enqueue(_request(project))
    await queue.claim(project, lease=LAPSED)

    assert await queue.repo.reap() == 1
    await queue.settle()

    again = await queue.claim(project, "w2")
    assert (again.id, again.attempts) == (job.id, 2)


async def test_a_job_abandoned_by_every_delivery_parks_as_delivery_exhausted(
    queue: QueueHarness, project: UUID
) -> None:
    job = await queue.repo.enqueue(_request(project, max_attempts=1))

    await queue.abandon_every_delivery(project)

    assert await _state(queue, job.id) is JobState.AWAITING_HUMAN
    (gate,) = await queue.gates.open_for_project(project)
    assert (gate.kind, gate.job_id) == ("delivery_exhausted", job.id)


async def test_grant_attempts_widens_and_never_narrows(queue: QueueHarness, project: UUID) -> None:
    job = await queue.repo.enqueue(_request(project, max_attempts=3))
    await queue.claim(project)

    assert await queue.repo.grant_attempts(job.id, owner="w1", max_attempts=5) is True
    assert await queue.repo.grant_attempts(job.id, owner="w1", max_attempts=2) is False
    held = await queue.repo.get(job.id)
    assert held is not None and held.max_attempts == 5


async def test_the_counts_agree_for_one_script(queue: QueueHarness, project: UUID) -> None:
    done = await queue.repo.enqueue(_request(project, "done"))
    await queue.claim(project)
    assert await queue.repo.ack(done.id, owner="w1")
    mine = await queue.repo.enqueue(_request(project, "mine"))
    await queue.repo.enqueue(_request(project, "theirs"))
    await queue.repo.enqueue(_request(project, "later-cycle", cycle=2))

    count = queue.repo.count_unsettled
    assert await count(project, cycle=1, phase=Phase.BUILD) == 2
    assert await count(project, cycle=1, phase=Phase.BUILD, exclude=mine.id) == 1
    depth = dict(await queue.repo.queue_depth(project))
    assert depth == {
        **{state: 0 for state in JobState},
        JobState.SUCCEEDED: 1,
        JobState.READY: 3,
    }


async def test_only_a_waiting_jobs_payload_can_be_replaced(
    queue: QueueHarness, project: UUID
) -> None:
    job = await queue.repo.enqueue(_request(project))

    assert await queue.repo.replace_payload(job.id, {"a": 1})
    claimed = await queue.repo.claim(project, owner="w1", lease=LIVE)
    assert claimed is not None and claimed.payload == {"a": 1}
    assert not await queue.repo.replace_payload(job.id, {"a": 2})


async def test_a_wait_can_leave_the_last_error_as_it_was(
    queue: QueueHarness, project: UUID
) -> None:
    job = await queue.repo.enqueue(_request(project))
    past = datetime.now(UTC) - timedelta(seconds=1)
    await queue.repo.claim(project, owner="w1", lease=LIVE)
    await queue.repo.defer(job.id, owner="w1", retry_at=past, error={"detail": "it failed"})
    await queue.repo.claim(project, owner="w1", lease=LIVE)

    assert await queue.repo.defer(
        job.id, owner="w1", retry_at=past, error={"detail": "waiting"}, keep_last_error=True
    )

    kept = await queue.repo.get(job.id)
    assert kept is not None and kept.last_error == {"detail": "it failed"}


async def test_a_job_freed_of_its_last_dependency_can_be_claimed(
    queue: QueueHarness, project: UUID
) -> None:
    first = await queue.repo.enqueue(_request(project, "first"))
    second = await queue.repo.enqueue(_request(project, "second", depends_on=(first.id,)))
    await queue.settle()
    assert (await queue.claim(project)).id == first.id

    try:
        removed = await queue.repo.remove_dependencies(second.id, (first.id,), {"freed": True})
    except DependencyRemovalRefused:
        pytest.skip("the restricted role deletes nothing; test_remove_dependencies is the owner's")
    assert removed
    assert not await queue.repo.remove_dependencies(first.id, (), {})  # already running
    await queue.settle()

    assert (await queue.claim(project, "w2")).id == second.id
