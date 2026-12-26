# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job queue's broker objects (#359, ADR-0044 section 2), on the in-memory broker."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from uuid import uuid4

import pytest

from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.rabbit_mq_job_topology_interface import (
    RabbitMqJobTopologyInterface,
)
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology


class RecordingBroker(InMemoryAmqpClient):
    """The in-memory broker, keeping what was declared; one declaration can be made to fail."""

    def __init__(self) -> None:
        super().__init__()
        self.declared: list[tuple[object, ...]] = []
        self.fail_next_queue = False

    async def declare_exchange(self, name: str, kind: str) -> None:
        self.declared.append(("exchange", name, kind))
        await super().declare_exchange(name, kind)

    async def declare_queue(
        self,
        name: str,
        *,
        arguments: Mapping[str, object] | None = None,
        durable: bool = True,
        exclusive: bool = False,
        auto_delete: bool = False,
    ) -> str:
        if self.fail_next_queue:
            self.fail_next_queue = False
            raise AmqpError("broker went away")
        self.declared.append(("queue", name, dict(arguments or {}), durable))
        return await super().declare_queue(
            name,
            arguments=arguments,
            durable=durable,
            exclusive=exclusive,
            auto_delete=auto_delete,
        )

    async def bind(self, queue: str, exchange: str, routing_key: str) -> None:
        self.declared.append(("bind", queue, exchange, routing_key))
        await super().bind(queue, exchange, routing_key)


SETTINGS = QueueRabbitMqConfig(wait_tiers_seconds=(1, 60))


async def topology(broker: InMemoryAmqpClient) -> RabbitMqJobTopology:
    await broker.connect()
    return RabbitMqJobTopology(broker, QueueNames("v"), SETTINGS)


def wait_arguments(ttl: int) -> dict[str, object]:
    return {"x-queue-type": "classic", "x-message-ttl": ttl, "x-dead-letter-exchange": "v.jobs"}


BASE = [
    ("exchange", "v.jobs", "topic"),
    ("exchange", "v.jobs.wait", "topic"),
    ("exchange", "v.jobs.dlx", "fanout"),
    ("queue", "v.jobs.dead", {"x-queue-type": "quorum", "x-delivery-limit": -1}, True),
    ("bind", "v.jobs.dead", "v.jobs.dlx", ""),
    ("queue", "v.jobs.wait.w1s", wait_arguments(1000), True),
    ("bind", "v.jobs.wait.w1s", "v.jobs.wait", "w1s.#"),
    ("queue", "v.jobs.wait.w1m", wait_arguments(60000), True),
    ("bind", "v.jobs.wait.w1m", "v.jobs.wait", "w1m.#"),
]


async def test_declare_base_declares_exchanges_dead_queue_and_tiers_once() -> None:
    broker = RecordingBroker()
    declared = await topology(broker)

    await asyncio.gather(declared.declare_base(), declared.declare_base())
    await declared.declare_base()

    assert broker.declared == BASE


async def test_a_declaration_that_fails_is_tried_again() -> None:
    broker = RecordingBroker()
    declared = await topology(broker)
    broker.fail_next_queue = True

    with pytest.raises(AmqpError):
        await declared.declare_base()
    await declared.declare_base()

    assert broker.declared[-len(BASE) :] == BASE


async def test_project_arguments_are_exact_and_cannot_be_changed_by_a_caller() -> None:
    declared = await topology(InMemoryAmqpClient())
    expected = {
        "x-queue-type": "quorum",
        "x-delivery-limit": 20,
        "x-dead-letter-exchange": "v.jobs.dlx",
        "x-dead-letter-strategy": "at-least-once",
        "x-overflow": "reject-publish",
        "x-consumer-timeout": 21_600_000,
    }

    first = declared.project_arguments()
    assert first == expected
    first.clear()

    assert declared.project_arguments() == expected


async def test_declare_project_binds_both_keys_and_is_idempotent() -> None:
    broker = RecordingBroker()
    declared = await topology(broker)
    project = uuid4()
    queue = f"v.jobs.{project}"

    assert await declared.declare_project(project) == queue
    assert await declared.declare_project(project) == queue

    assert broker.declared == [
        *BASE,
        ("queue", queue, declared.project_arguments(), True),
        ("bind", queue, "v.jobs", f"job.{project}"),
        ("bind", queue, "v.jobs", f"*.job.{project}"),
    ]


async def test_wait_tier_expiry_routes_back_to_the_project_queue() -> None:
    broker = InMemoryAmqpClient()
    declared = await topology(broker)
    names = QueueNames("v")
    project = uuid4()
    queue = await declared.declare_project(project)

    await broker.publish("v.jobs", names.project_key(project), b"now", AmqpProperties())
    await broker.publish("v.jobs.wait", names.wait_key(1, project), b"later", AmqpProperties())
    assert await broker.queue_depth(queue) == 1
    assert await broker.queue_depth("v.jobs.wait.w1s") == 1

    await broker.expire("v.jobs.wait.w1s")

    first = await broker.get(queue)
    second = await broker.get(queue)
    assert first is not None and first.body == b"now"
    assert second is not None and second.body == b"later"
    assert second.routing_key == names.wait_key(1, project)


async def test_topology_satisfies_its_interface() -> None:
    assert isinstance(await topology(InMemoryAmqpClient()), RabbitMqJobTopologyInterface)
