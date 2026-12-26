# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job topology against a real RabbitMQ (ADR-0044's "verification owed"); skipped
without one. Set `VIBEY_TEST_AMQP_URL`. Every object here is deleted by expiry."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Mapping
from uuid import uuid4

import pytest

from vibey.domain.engine.models.queue_rabbit_mq_config import QueueRabbitMqConfig
from vibey.domain.engine.services.queue_names import QueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.engine.services.rabbit_mq_job_topology import RabbitMqJobTopology

URL = os.environ.get("VIBEY_TEST_AMQP_URL", "")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not URL, reason="set VIBEY_TEST_AMQP_URL to run against a real RabbitMQ"),
]


class ExpiringClient(AmqpClient):
    """Every queue declared here removes itself once unused."""

    async def declare_queue(
        self,
        name: str,
        *,
        arguments: Mapping[str, object] | None = None,
        durable: bool = True,
        exclusive: bool = False,
        auto_delete: bool = False,
    ) -> str:
        return await super().declare_queue(
            name,
            arguments={**(arguments or {}), "x-expires": 600000},
            durable=durable,
            exclusive=exclusive,
            auto_delete=auto_delete,
        )


async def test_a_real_broker_accepts_every_argument_and_returns_a_waited_message() -> None:
    client = ExpiringClient(AmqpSettings(URL, connection_name="vibey-test"))
    names = QueueNames(f"vibey-test-{uuid4().hex[:8]}")
    settings = QueueRabbitMqConfig(wait_tiers_seconds=(1,))
    project = uuid4()
    try:
        await client.connect()
        queue = await RabbitMqJobTopology(client, names, settings).declare_project(project)
        # A second instance declares the same things again: the broker must accept that.
        await RabbitMqJobTopology(client, names, settings).declare_project(project)

        await client.publish(
            names.wait_exchange(), names.wait_key(1, project), b"later", AmqpProperties()
        )
        for _ in range(60):
            if delivery := await client.get(queue):
                break
            await asyncio.sleep(0.05)

        assert delivery is not None and delivery.body == b"later"
        assert delivery.routing_key == names.wait_key(1, project)
        await delivery.complete()
    finally:
        await client.close()
