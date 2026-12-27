# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A dispatch goes to its project queue when due, else to a wait tier (#360)."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from tests.fakes.dispatch_records import (
    FakeDispatchingJobRecords,
    FakeDispatchOutboxWriter,
    FakeDispatchRelay,
)
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.domain.engine.services.wait_tier_plan import WaitTierPlan
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.dispatch_publisher import DispatchPublisher
from vibey.infrastructure.engine.services.dispatch_relay import DispatchRelay
from vibey.infrastructure.engine.services.interfaces.dispatch_publisher_interface import (
    DispatchPublisherInterface,
)
from vibey.infrastructure.engine.services.interfaces.dispatch_relay_interface import (
    DispatchRelayInterface,
)
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology

NOW = datetime(2027, 1, 1, tzinfo=UTC)
NAMES = QueueNames("v")
SETTINGS = QueueRabbitMqConfig()


class _Clock:
    def now(self) -> datetime:
        return NOW


def _publisher(broker: InMemoryAmqpClient) -> DispatchPublisher:
    return DispatchPublisher(
        broker,
        NAMES,
        RabbitMqJobTopology(broker, NAMES, SETTINGS),
        WaitTierPlan(SETTINGS.wait_tiers_seconds),
        _Clock(),
    )


def _dispatch(delay: int = 0) -> JobDispatch:
    return JobDispatch(uuid4(), uuid4(), 1, "build.implement", NOW + timedelta(seconds=delay))


async def test_due_dispatch_goes_to_the_project_queue() -> None:
    broker, dispatch = InMemoryAmqpClient(), _dispatch()
    await _publisher(broker).publish(dispatch)

    delivery = await broker.get(NAMES.project_queue(dispatch.project_id))

    assert delivery is not None
    assert JobDispatch.job_dispatch_codec().from_bytes(delivery.body) == dispatch
    ((_, _, _, properties),) = broker.published
    assert (properties.message_id, properties.type, properties.delivery_mode) == (
        dispatch.message_id,
        "job.dispatch",
        2,
    )
    assert properties.correlation_id


async def test_future_dispatch_goes_to_the_largest_fitting_tier() -> None:
    broker, dispatch = InMemoryAmqpClient(), _dispatch(90)
    await _publisher(broker).publish(dispatch)

    assert await broker.queue_depth(NAMES.wait_queue(30)) == 1
    assert await broker.queue_depth(NAMES.project_queue(dispatch.project_id)) == 0


async def test_expired_tier_message_reaches_the_project_queue() -> None:
    broker, dispatch = InMemoryAmqpClient(), _dispatch(90)
    await _publisher(broker).publish(dispatch)

    await broker.expire(NAMES.wait_queue(30))

    assert await broker.queue_depth(NAMES.project_queue(dispatch.project_id)) == 1


async def test_a_refused_confirm_raises() -> None:
    class _Refusing(InMemoryAmqpClient):
        async def publish(self, *args: object, **kwargs: object) -> None:
            raise AmqpPublishError("nack")

    with pytest.raises(AmqpPublishError):
        await _publisher(_Refusing()).publish(_dispatch())


class _BrokenOrm:
    @asynccontextmanager
    async def autocommit(self):  # type: ignore[no-untyped-def]
        raise RuntimeError("no database")
        yield


class _Logger:
    def __init__(self) -> None:
        self.warnings: list[str] = []

    def warning(self, event: str, **kwargs: object) -> None:
        self.warnings.append(event)


async def test_flush_soon_swallows_and_logs() -> None:
    logger = _Logger()
    publisher = _publisher(InMemoryAmqpClient())
    relay = DispatchRelay(_BrokenOrm(), publisher, None, SETTINGS, logger)  # type: ignore[arg-type]

    await relay.flush_soon()
    await relay.publish(_dispatch())

    assert logger.warnings == ["queue.relay_failed"]


async def test_the_fake_relay_sends_each_row_once_and_keeps_a_refused_one() -> None:
    broker, writer = InMemoryAmqpClient(), FakeDispatchOutboxWriter()
    records = FakeDispatchingJobRecords(writer=writer)
    publisher = _publisher(broker)
    relay = FakeDispatchRelay(publisher, writer, records)
    project = uuid4()
    job = await records.enqueue(
        EnqueueRequest(
            project_id=project,
            cycle=1,
            phase=Phase.BUILD,
            kind="build.implement",
            idempotency_key="a",
            payload={},
        )
    )

    relay.fail_next = 1
    await relay.flush_soon()
    assert records.dispatched_at[job.id] is None
    assert await relay.drain() == 1
    assert await relay.drain() == 0

    assert records.dispatched_at[job.id] is not None
    assert isinstance(publisher, DispatchPublisherInterface)
    assert isinstance(relay, DispatchRelayInterface)
