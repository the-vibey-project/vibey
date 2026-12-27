# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The topology's arguments against a real RabbitMQ: ADR-0047's owed items 3, 4 and 6."""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import uuid4

import aio_pika
import pytest

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology


@pytest.fixture
async def names(amqp_url: str) -> AsyncIterator[SurfaceQueueNames]:
    """Names of this run's own, deleted afterwards: the queues are durable."""
    names = SurfaceQueueNames(f"t{uuid4().hex[:12]}")
    yield names
    connection = await aio_pika.connect(amqp_url)
    async with connection:
        channel = await connection.channel()
        for queue in (
            names.write_queue(SurfaceName.CACHE),
            names.read_queue(SurfaceName.CACHE),
            names.dead_queue(SurfaceName.CACHE),
        ):
            await channel.queue_delete(queue)
        for exchange in (names.request_exchange(), names.dead_exchange()):
            await channel.exchange_delete(exchange)


@pytest.fixture
async def client(amqp_url: str) -> AsyncIterator[AmqpClient]:
    client = AmqpClient(AmqpSettings(amqp_url))
    yield client
    await client.close()


async def test_the_broker_accepts_every_argument(
    amqp_url: str, client: AmqpClient, names: SurfaceQueueNames
) -> None:
    await SurfaceLaneTopology(client, names, SurfacesConfig()).declare(SurfaceName.CACHE)
    second = AmqpClient(AmqpSettings(amqp_url))
    try:  # the lane and the client both declare: the second time is accepted too
        await SurfaceLaneTopology(second, names, SurfacesConfig()).declare(SurfaceName.CACHE)
    finally:
        await second.close()

    for key in ("cache", "cache.read"):
        await client.publish(names.request_exchange(), key, b"x", AmqpProperties())
    for queue in (names.write_queue(SurfaceName.CACHE), names.read_queue(SurfaceName.CACHE)):
        assert await client.queue_depth(queue) == 1


@pytest.mark.parametrize(
    ("settings", "key"),
    [
        (SurfacesConfig(write_max_length=1), "cache"),
        (SurfacesConfig(read_max_length=1), "cache.read"),
    ],
)
async def test_a_full_reject_publish_queue_nacks_a_confirmed_publish(
    client: AmqpClient, names: SurfaceQueueNames, settings: SurfacesConfig, key: str
) -> None:
    await SurfaceLaneTopology(client, names, settings).declare(SurfaceName.CACHE)

    # A quorum queue's limit is soft: it may take a publish or two past it before refusing.
    with pytest.raises(AmqpPublishError):
        for _ in range(10):
            await client.publish(names.request_exchange(), key, b"x", AmqpProperties())


async def test_a_ten_mebibyte_message_is_accepted(client: AmqpClient) -> None:
    queue = await client.declare_queue("", durable=False, exclusive=True)

    await client.publish("", queue, bytes(10 * 1024 * 1024), AmqpProperties())

    assert await client.queue_depth(queue) == 1
