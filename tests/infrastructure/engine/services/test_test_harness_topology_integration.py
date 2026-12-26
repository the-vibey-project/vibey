# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The harness topology against a real RabbitMQ (ADR-0045 verification owed, #737)."""

import asyncio
from uuid import uuid4

import aio_pika
import pytest

from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services import test_harness_names as names_module
from vibey.infrastructure.engine.services import test_harness_settings as settings_module
from vibey.infrastructure.engine.services import test_harness_topology as topology_module

pytestmark = pytest.mark.integration


class Machine:
    """One uniquely named machine's topology, deleted again afterwards."""

    def __init__(self, url: str) -> None:
        self.names = names_module.TestHarnessNames(
            prefix=f"vibey-test-{uuid4().hex[:8]}", instance="m1"
        )
        self.url = url
        self.settings = settings_module.TestHarnessSettings.from_sources(
            None, {"HOME": "/h"}, hostname="t"
        )

    def topology(self, client: AmqpClient) -> topology_module.TestHarnessTopology:
        return topology_module.TestHarnessTopology(
            client=client, names=self.names, settings=self.settings
        )

    async def delete(self) -> None:
        connection = await aio_pika.connect(self.url)
        async with connection:
            channel = await connection.channel()
            for queue in (self.names.request_queue(), self.names.dead_queue()):
                await channel.queue_delete(queue)
            for exchange in (self.names.exchange(), self.names.dead_exchange()):
                await channel.exchange_delete(exchange)


async def test_real_broker_accepts_every_argument(amqp_url: str) -> None:
    machine = Machine(amqp_url)
    client = AmqpClient(AmqpSettings(amqp_url, connection_name="vibey-test"))
    try:
        await client.connect()
        await machine.topology(client).declare()
        assert await client.queue_depth(machine.names.request_queue()) == 0
        assert await client.queue_depth(machine.names.dead_queue()) == 0
    finally:
        await client.close()
        await machine.delete()


async def test_single_active_consumer_idles_the_second(amqp_url: str) -> None:
    machine = Machine(amqp_url)
    first, second = (
        AmqpClient(AmqpSettings(amqp_url, connection_name=name))
        for name in ("vibey-test-first", "vibey-test-second")
    )
    seen: dict[str, list[bytes]] = {"first": [], "second": []}

    def into(name: str):  # type: ignore[no-untyped-def]
        async def handle(delivery: AmqpDeliveryInterface) -> None:
            seen[name].append(delivery.body)
            await delivery.complete()

        return handle

    try:
        for client in (first, second):
            await client.connect()
            await machine.topology(client).declare()
        queue = machine.names.request_queue()
        await first.consume(queue, prefetch=1, handler=into("first"))
        await second.consume(queue, prefetch=1, handler=into("second"))
        for index in range(5):
            await first.publish(
                machine.names.exchange(),
                machine.names.routing_key(),
                str(index).encode(),
                AmqpProperties(),
            )
        for _ in range(100):
            if len(seen["first"]) == 5:
                break
            await asyncio.sleep(0.05)
        assert len(seen["first"]) == 5
        assert seen["second"] == []
    finally:
        await first.close()
        await second.close()
        await machine.delete()
