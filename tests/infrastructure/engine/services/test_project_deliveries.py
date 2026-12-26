# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A worker's buffered and held deliveries (#361, ADR-0044 sections 5 and 11)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import timedelta
from uuid import uuid4

import pytest

from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.interfaces.project_deliveries_interface import (
    ProjectDeliveriesInterface,
)
from vibey.infrastructure.engine.services.project_deliveries import ProjectDeliveries
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology

SOON = timedelta(seconds=0)
NAMES = QueueNames("v")


class Broker(InMemoryAmqpClient):
    """The in-memory broker, keeping each consumer's handler and able to refuse one."""

    def __init__(self) -> None:
        super().__init__()
        self.handlers: list[Callable[[AmqpDeliveryInterface], Awaitable[None]]] = []
        self.refuse_next_consume = False

    async def consume(
        self,
        queue: str,
        *,
        prefetch: int,
        handler: Callable[[AmqpDeliveryInterface], Awaitable[None]],
        exclusive: bool = False,
    ) -> str:
        if self.refuse_next_consume:
            self.refuse_next_consume = False
            raise AmqpError("broker went away")
        self.handlers.append(handler)
        return await super().consume(queue, prefetch=prefetch, handler=handler, exclusive=exclusive)


async def started(broker: Broker, *, prefetch: int = 1) -> ProjectDeliveries:
    await broker.connect()
    topology = RabbitMqJobTopology(broker, NAMES, QueueRabbitMqConfig())
    return ProjectDeliveries(broker, topology, prefetch=prefetch)


async def push(broker: Broker, project_id: object, *bodies: bytes) -> str:
    queue = NAMES.project_queue(project_id)  # type: ignore[arg-type]
    for body in bodies:
        await broker.publish("", queue, body, AmqpProperties())
    return queue


async def test_prefetch_bounds_the_buffer() -> None:
    broker, project = Broker(), uuid4()
    deliveries = await started(broker, prefetch=2)
    await deliveries.ensure_started(project)
    await deliveries.ensure_started(project)
    queue = await push(broker, project, b"1", b"2", b"3")

    first, second = deliveries.next_buffered(), deliveries.next_buffered()
    assert first is not None and second is not None
    assert (first.body, second.body) == (b"1", b"2")
    assert deliveries.next_buffered() is None
    assert await broker.queue_depth(queue) == 1
    assert len(broker.handlers) == 1


async def test_hold_then_settle_acks_that_delivery() -> None:
    broker, project, job, other = Broker(), uuid4(), uuid4(), uuid4()
    deliveries = await started(broker, prefetch=2)
    await deliveries.ensure_started(project)
    await push(broker, project, b"1", b"2")
    first, second = deliveries.next_buffered(), deliveries.next_buffered()
    assert first is not None and second is not None
    deliveries.hold(job, first)
    deliveries.hold(other, second)

    assert await deliveries.settle_held(job) is True
    assert await first.complete() is False  # already acked
    assert await second.complete() is True  # still unsettled until now
    assert await deliveries.settle_held(job) is False


async def test_a_second_delivery_of_a_held_job_is_settled_with_the_first() -> None:
    broker, project, job = Broker(), uuid4(), uuid4()
    deliveries = await started(broker, prefetch=2)
    await deliveries.ensure_started(project)
    queue = await push(broker, project, b"1", b"1")
    first, again = deliveries.next_buffered(), deliveries.next_buffered()
    assert first is not None and again is not None
    deliveries.hold(job, first)
    deliveries.hold(job, again)

    assert await deliveries.settle_held(job) is True
    assert (await first.complete(), await again.complete()) == (False, False)
    assert await broker.queue_depth(queue) == 0


async def test_stop_returns_unheld_buffered_deliveries() -> None:
    broker, project, job = Broker(), uuid4(), uuid4()
    deliveries = await started(broker, prefetch=3)
    await deliveries.ensure_started(project)
    queue = await push(broker, project, b"held", b"a", b"b")
    held = deliveries.next_buffered()
    assert held is not None
    deliveries.hold(job, held)

    assert await deliveries.stop() == 2
    assert await broker.queue_depth(queue) == 2
    assert await broker.consumer_count(queue) == 0
    back = await broker.get(queue)
    assert back is not None and back.delivery_count == 1
    assert deliveries.next_buffered() is None
    assert await deliveries.wait_buffered(SOON) is False
    assert await deliveries.settle_held(job) is True
    assert await deliveries.stop() == 0
    await deliveries.ensure_started(project)  # stopped: it does not consume again
    assert await broker.consumer_count(queue) == 0


async def test_a_push_that_lands_after_stop_goes_straight_back() -> None:
    broker, project = Broker(), uuid4()
    deliveries = await started(broker)
    await deliveries.ensure_started(project)
    queue = await push(broker, project)
    await deliveries.stop()
    await push(broker, project, b"late")
    late = await broker.get(queue)
    assert late is not None

    await broker.handlers[0](late)

    assert deliveries.next_buffered() is None
    assert await broker.queue_depth(queue) == 1


async def test_stop_before_start_returns_nothing() -> None:
    assert await (await started(Broker())).stop() == 0


async def test_one_project_per_instance() -> None:
    deliveries = await started(Broker())
    await deliveries.ensure_started(uuid4())
    with pytest.raises(RuntimeError, match="one project"):
        await deliveries.ensure_started(uuid4())


async def test_a_start_that_failed_is_tried_again() -> None:
    broker, project = Broker(), uuid4()
    deliveries = await started(broker)
    broker.refuse_next_consume = True
    with pytest.raises(AmqpError):
        await deliveries.ensure_started(project)

    await deliveries.ensure_started(project)

    assert await broker.consumer_count(NAMES.project_queue(project)) == 1


async def test_prefetch_is_fixed_once_started() -> None:
    broker, project = Broker(), uuid4()
    deliveries = await started(broker)
    with pytest.raises(ValueError, match="at least 1"):
        deliveries.set_prefetch(0)
    with pytest.raises(ValueError, match="at least 1"):
        await started(Broker(), prefetch=0)
    deliveries.set_prefetch(2)
    await deliveries.ensure_started(project)
    queue = await push(broker, project, b"1", b"2", b"3")
    assert await broker.queue_depth(queue) == 1
    with pytest.raises(RuntimeError, match="before"):
        deliveries.set_prefetch(3)
    assert isinstance(deliveries, ProjectDeliveriesInterface)
