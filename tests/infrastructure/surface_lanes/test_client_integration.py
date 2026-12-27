# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A full real write queue refuses the client at once (ADR-0047's owed item 4)."""

from __future__ import annotations

from uuid import uuid4

import aio_pika
import pytest

from tests.fakes.observability import RecordingLogger
from tests.fakes.system import FakeClock
from vibey.domain.engine.models.surface_lane_unavailable import SurfaceLaneUnavailable
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.engine.services.surface_caller_scope import SurfaceCallerScope
from vibey.infrastructure.engine.services.surface_lane_client import SurfaceLaneClient
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_reply_router import SurfaceReplyRouter


async def test_a_full_real_write_queue_is_unavailable(amqp_url: str) -> None:
    names = SurfaceQueueNames(f"t{uuid4().hex[:12]}")
    settings = SurfacesConfig(write_max_length=1)
    amqp = AmqpClient(AmqpSettings(amqp_url))
    client = SurfaceLaneClient(
        client=amqp,
        topology=SurfaceLaneTopology(amqp, names, settings),
        router=SurfaceReplyRouter(amqp, logger=RecordingLogger()),
        names=names,
        settings=settings,
        clock=FakeClock(),
        caller=SurfaceCallerScope(process="test:1"),
    )
    send = {"channel_id": "c", "message": "m"}
    try:
        # A quorum queue's limit is soft: it may take a publish or two past it before refusing.
        with pytest.raises(SurfaceLaneUnavailable, match="the broker refused the request"):
            for _ in range(10):
                await client.call(SurfaceName.MESSAGING, "send_message", send)
    finally:
        await client.close()
        await amqp.close()
        connection = await aio_pika.connect(amqp_url)
        async with connection:
            channel = await connection.channel()
            surface = SurfaceName.MESSAGING
            for queue in (
                names.write_queue(surface),
                names.read_queue(surface),
                names.dead_queue(surface),
            ):
                await channel.queue_delete(queue)
            for exchange in (names.request_exchange(), names.dead_exchange()):
                await channel.exchange_delete(exchange)
