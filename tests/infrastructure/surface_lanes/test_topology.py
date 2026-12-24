# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each surface lane's exchanges, queues and bindings, with their exact arguments (ADR-0047 §4)."""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.surface_lane_topology_interface import (
    SurfaceLaneTopologyInterface,
)
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology

WRITE = {
    "x-queue-type": "quorum",
    "x-single-active-consumer": True,
    "x-delivery-limit": 7,
    "x-dead-letter-exchange": "vibey.surface.dlx",
    "x-dead-letter-strategy": "at-least-once",
    "x-overflow": "reject-publish",
    "x-max-length": 11,
    "x-consumer-timeout": 13_000,
}
READ = {
    "x-queue-type": "classic",
    "x-single-active-consumer": True,
    "x-dead-letter-exchange": "vibey.surface.dlx",
    "x-overflow": "reject-publish",
    "x-max-length": 17,
}
SETTINGS = SurfacesConfig(
    delivery_limit=7, write_max_length=11, consumer_timeout_seconds=13, read_max_length=17
)


class Recording(InMemoryAmqpClient):
    """The in-memory broker, keeping what it was asked to declare."""

    def __init__(self) -> None:
        super().__init__()
        self.declarations: list[tuple[object, ...]] = []
        self.failing_binds = 0

    async def declare_exchange(self, name: str, kind: str) -> None:
        await super().declare_exchange(name, kind)
        self.declarations.append(("exchange", name, kind))

    async def declare_queue(
        self,
        name: str,
        *,
        arguments: Mapping[str, object] | None = None,
        durable: bool = True,
        exclusive: bool = False,
        auto_delete: bool = False,
    ) -> str:
        real = await super().declare_queue(
            name,
            arguments=arguments,
            durable=durable,
            exclusive=exclusive,
            auto_delete=auto_delete,
        )
        self.declarations.append(("queue", real, dict(arguments or {}), durable))
        return real

    async def bind(self, queue: str, exchange: str, routing_key: str) -> None:
        if self.failing_binds:
            self.failing_binds -= 1
            raise AmqpError("the broker said no")
        await super().bind(queue, exchange, routing_key)
        self.declarations.append(("binding", queue, exchange, routing_key))


def _topology(client: InMemoryAmqpClient) -> SurfaceLaneTopology:
    return SurfaceLaneTopology(client, SurfaceQueueNames(), SETTINGS)


def test_topology_satisfies_its_interface() -> None:
    assert isinstance(_topology(InMemoryAmqpClient()), SurfaceLaneTopologyInterface)


def test_write_arguments_are_exact() -> None:
    assert _topology(InMemoryAmqpClient()).write_arguments(SurfaceName.CACHE) == WRITE


def test_read_arguments_are_exact() -> None:
    topology = _topology(InMemoryAmqpClient())

    assert topology.read_arguments(SurfaceName.CACHE) == READ
    assert topology.dead_arguments() == {
        "x-queue-type": "quorum",
        "x-delivery-limit": -1,  # evidence is never dropped for being handed out too often
    }


async def test_declare_creates_every_object_once() -> None:
    client = Recording()
    topology = _topology(client)

    await topology.declare(SurfaceName.CACHE)
    await topology.declare(SurfaceName.CACHE)

    request, dead = "vibey.surface", "vibey.surface.dlx"
    write, read, buried = (f"vibey.surface.cache{end}" for end in ("", ".read", ".dead"))
    assert client.declarations == [
        ("exchange", request, "topic"),
        ("exchange", dead, "direct"),
        ("queue", write, WRITE, True),
        ("binding", write, request, "cache"),
        ("queue", read, READ, True),
        ("binding", read, request, "cache.read"),
        ("queue", buried, {"x-queue-type": "quorum", "x-delivery-limit": -1}, True),
        ("binding", buried, dead, "cache"),
        ("binding", buried, dead, "cache.read"),
    ]


@pytest.mark.parametrize(
    ("key", "queue"),
    [("cache", "vibey.surface.cache"), ("cache.read", "vibey.surface.cache.read")],
)
async def test_routing_keys_reach_their_queues_and_the_dead_queue(key: str, queue: str) -> None:
    client = InMemoryAmqpClient()
    await _topology(client).declare(SurfaceName.CACHE)

    await client.publish("vibey.surface", key, b"request", AmqpProperties())
    delivery = await client.get(queue)
    assert delivery is not None
    await delivery.dead_letter()

    buried = await client.get("vibey.surface.cache.dead")
    assert buried is not None and (buried.body, buried.routing_key) == (b"request", key)


async def test_a_failed_declare_is_retried_next_time() -> None:
    client = Recording()
    client.failing_binds = 1
    topology = _topology(client)

    with pytest.raises(AmqpError, match="the broker said no"):
        await topology.declare(SurfaceName.CACHE)
    await topology.declare(SurfaceName.CACHE)

    assert await client.queue_depth("vibey.surface.cache.dead") == 0
