# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A real quorum queue's delivery limit reaches the dead queue and is drained."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import RecordingLogger
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.surface_dead_letter_reconciler import (
    SurfaceDeadLetterReconciler,
)
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_ledger_recorder import SurfaceLedgerRecorder

pytestmark = pytest.mark.integration


async def test_a_real_delivery_limit_dead_letter_is_drained(amqp_url: str) -> None:
    names = SurfaceQueueNames(prefix=f"vibey-test-{uuid4().hex[:8]}")
    settings = SurfacesConfig(delivery_limit=1)
    clock = FakeClock(datetime.now(UTC))
    client = AmqpClient(AmqpSettings(amqp_url))
    rows = InMemorySurfaceDeadLetterRepository(clock)
    queue = names.write_queue(SurfaceName.EMAIL)
    await client.connect()
    try:
        await SurfaceLaneTopology(client, names, settings).declare(SurfaceName.EMAIL)
        now = clock.now()
        request = SurfaceRequest(
            request_id="r1",
            op_id="op-1",
            surface=SurfaceName.EMAIL,
            operation="send_email",
            args={"to_addr": "a@example.test", "subject": "s", "body": "b"},
            requested_at=now,
            start_by=now + timedelta(seconds=30),
            caller=SurfaceCaller(process="test"),
        )
        await client.publish(
            names.request_exchange(),
            names.write_key(SurfaceName.EMAIL),
            SurfaceProtocolCodec().request_to_bytes(request),
            AmqpProperties(),
        )

        # A lane that dies holding the message: its channel closes with it unsettled. An
        # explicit requeue would not do, as RabbitMQ 4.3 does not count one to the limit.
        dead = names.dead_queue(SurfaceName.EMAIL)
        async with asyncio.timeout(30):
            while not await client.queue_depth(dead):
                got = asyncio.Event()

                async def hold(_: AmqpDeliveryInterface, got: asyncio.Event = got) -> None:
                    got.set()

                holder = AmqpClient(AmqpSettings(amqp_url))
                await holder.connect()
                await holder.consume(queue, prefetch=1, handler=hold)
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(got.wait(), timeout=2)
                await holder.close()
                await asyncio.sleep(0.05)

        reconciler = SurfaceDeadLetterReconciler(
            surface=SurfaceName.EMAIL,
            client=client,
            names=names,
            dead_letters=rows,
            operations=InMemorySurfaceOperationRepository(clock),
            recorder=SurfaceLedgerRecorder(
                ledger=InMemoryLedgerRepository(None),
                projects=InMemoryProjectRepository(),
                clock=clock,
                logger=RecordingLogger(),
            ),
            settings=settings,
            clock=clock,
            logger=RecordingLogger(),
            instance="one",
        )
        assert await reconciler.drain() == 1
        (row,) = await rows.recent()
        assert row.reason == "delivery_limit"
    finally:
        await client.close()
