# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A pushed delivery is the worker's wakeup (#361, ADR-0044 section 11)."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest

from vibey.application.engine.services.interfaces.job_ready_notifier_interface import (
    JobReadyNotifierInterface,
)
from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.rabbit_mq_job_wakeup_interface import (
    RabbitMqJobWakeupInterface,
)
from vibey.infrastructure.engine.services.project_deliveries import ProjectDeliveries
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology
from vibey.infrastructure.engine.services.rabbit_mq_job_wakeup import RabbitMqJobWakeup

NAMES = QueueNames("v")


async def wakeup_on(broker: InMemoryAmqpClient) -> RabbitMqJobWakeup:
    await broker.connect()
    topology = RabbitMqJobTopology(broker, NAMES, QueueRabbitMqConfig())
    return RabbitMqJobWakeup(ProjectDeliveries(broker, topology))


async def test_wakes_on_push() -> None:
    broker, project = InMemoryAmqpClient(), uuid4()
    wakeup = await wakeup_on(broker)
    waiting = asyncio.create_task(wakeup.wait_for_job_ready(project, timeout=timedelta(seconds=30)))
    while not await broker.consumer_count(NAMES.project_queue(project)):
        await asyncio.sleep(0)

    await broker.publish("", NAMES.project_queue(project), b"job", AmqpProperties())

    assert await waiting is True
    # Still buffered, so there is still work to claim.
    assert await wakeup.wait_for_job_ready(project, timeout=timedelta(0)) is True


async def test_times_out_without_push() -> None:
    wakeup = await wakeup_on(InMemoryAmqpClient())
    assert await wakeup.wait_for_job_ready(uuid4(), timeout=timedelta(milliseconds=1)) is False


async def test_it_cannot_wait_for_every_project() -> None:
    wakeup = await wakeup_on(InMemoryAmqpClient())
    with pytest.raises(ValueError, match="one project"):
        await wakeup.wait_for_job_ready(None, timeout=timedelta(0))


async def test_wakeup_satisfies_job_ready_notifier() -> None:
    wakeup = await wakeup_on(InMemoryAmqpClient())
    assert isinstance(wakeup, JobReadyNotifierInterface)
    assert isinstance(wakeup, RabbitMqJobWakeupInterface)
