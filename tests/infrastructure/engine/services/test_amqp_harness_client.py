# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue backend's requester over the in-memory broker (#739, 8.e)."""

import asyncio
import dataclasses
from pathlib import Path

import pytest

from tests.fakes.harness_instance import ScriptedHarnessInstance
from tests.fakes.harness_requests import FixedRequestBuilder, ScriptedFastPath
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services import amqp_harness_client as ac
from vibey.infrastructure.engine.services.interfaces import (
    amqp_harness_client_interface as ac_interface,
)
from vibey.infrastructure.engine.services.interfaces import (
    harness_client_interface as port_interface,
)
from vibey.infrastructure.engine.services.test_harness_names import TestHarnessNames
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings
from vibey.infrastructure.engine.services.test_harness_topology import TestHarnessTopology

CODEC = TestHarnessCodec()
NAMES = TestHarnessNames(prefix="vibey", instance="memory")


class Harness:
    """A client over one in-memory broker, and a responder that answers the request queue."""

    def __init__(
        self,
        *,
        broker: InMemoryAmqpClient | None = None,
        fast_path: ScriptedFastPath | None = None,
        wait: int = 5,
    ) -> None:
        self.broker = broker or InMemoryAmqpClient()
        self.fast_path = fast_path or ScriptedFastPath()
        settings = dataclasses.replace(
            TestHarnessSettings.from_sources(None, {"HOME": "/memory"}, hostname="memory"),
            wait_seconds=wait,
        )
        self.topology = TestHarnessTopology(client=self.broker, names=NAMES, settings=settings)
        self.client = ac.AmqpHarnessClient(
            client=self.broker,
            names=NAMES,
            codec=CODEC,
            builder=FixedRequestBuilder(command=("pytest",)),
            fast_path=self.fast_path,
            settings=settings,
        )
        self.requests: list[AmqpDeliveryInterface] = []
        self.instance = ScriptedHarnessInstance()

    async def respond(self) -> None:
        async def answer(delivery: AmqpDeliveryInterface) -> None:
            self.requests.append(delivery)
            result = await self.instance.handle(CODEC.from_bytes(delivery.body))
            await self.broker.publish(
                "",
                delivery.properties.reply_to or "",
                CODEC.to_bytes(result),
                AmqpProperties(correlation_id=delivery.properties.correlation_id),
                mandatory=False,
            )
            await delivery.complete()

        await self.broker.consume(NAMES.request_queue(), prefetch=4, handler=answer)

    async def request(self, *argv: str):  # type: ignore[no-untyped-def]
        return await self.client.request(
            cwd=Path("/memory/repo"), argv=argv, gates=(), fresh=False, environ={}
        )


async def test_request_round_trip() -> None:
    harness = Harness()
    await harness.topology.declare()
    await harness.respond()

    result = await harness.request("-q")

    (delivery,) = harness.requests
    assert result.status is AnswerStatus.EXECUTED
    assert str(result.request_id) == delivery.properties.message_id
    assert delivery.properties.type == "test.request"
    assert delivery.properties.delivery_mode == 2


async def test_concurrent_requests_do_not_cross() -> None:
    harness = Harness()
    await harness.topology.declare()
    first = asyncio.create_task(harness.request("a"))
    second = asyncio.create_task(harness.request("b"))
    while await harness.broker.queue_depth(NAMES.request_queue()) != 2:
        await asyncio.sleep(0)

    await harness.respond()

    ids = [d.properties.correlation_id for d in harness.requests]
    assert [str((await first).request_id), str((await second).request_id)] == ids
    assert ids[0] != ids[1]


async def test_fast_path_publishes_nothing() -> None:
    recorded = await ScriptedHarnessInstance().handle(
        await FixedRequestBuilder(command=("pytest",)).build(
            cwd=Path("/memory/repo"), argv=("-q",), gates=(), fresh=False, grant=False, environ={}
        )
    )
    harness = Harness(fast_path=ScriptedFastPath({("/memory/repo", ("-q",)): recorded}))

    result = await harness.request("-q")

    assert result.run_id == recorded.run_id
    assert harness.broker.published == []


class Unreachable(InMemoryAmqpClient):
    async def consumer_count(self, queue: str) -> int | None:
        raise OSError("connection refused")


async def test_unavailable_reasons() -> None:
    harness = Harness()
    queue = NAMES.request_queue()
    assert await harness.client.unavailable_reason() == f"no harness service has declared {queue}"
    await harness.topology.declare()
    assert await harness.client.unavailable_reason() == f"no harness service consumes {queue}"
    await harness.respond()
    assert await harness.client.unavailable_reason() is None
    harness = Harness(broker=Unreachable())
    assert await harness.client.unavailable_reason() == "broker unreachable: connection refused"


async def test_still_running_after_the_wait() -> None:
    harness = Harness(wait=0)
    await harness.topology.declare()

    result = await harness.request()

    assert result.status is AnswerStatus.STILL_RUNNING
    assert (result.backend, result.outcome) == ("rabbitmq", None)
    assert result.detail == ac.AmqpHarnessClient.STILL_GOING


async def test_unknown_and_undecodable_replies_are_dropped() -> None:
    harness = Harness(wait=0)
    await harness.topology.declare()
    await harness.request()
    reply_to = (await harness.broker.get(NAMES.request_queue())).properties.reply_to  # type: ignore[union-attr]
    for body in (b"junk", b"junk"):
        await harness.broker.publish(
            "", reply_to or "", body, AmqpProperties(correlation_id="unknown"), mandatory=False
        )

    assert await harness.broker.queue_depth(reply_to or "") == 0


async def test_close_cancels_the_reply_consumer_once() -> None:
    harness = Harness(wait=0)
    await harness.topology.declare()
    await harness.client.close()
    await harness.request()
    reply_to = (await harness.broker.get(NAMES.request_queue())).properties.reply_to  # type: ignore[union-attr]

    await harness.client.close()
    await harness.client.close()

    assert await harness.broker.consumer_count(reply_to or "") in (0, None)


@pytest.mark.parametrize(
    "interface", [ac_interface.AmqpHarnessClientInterface, port_interface.HarnessClientInterface]
)
def test_client_satisfies_its_interfaces(interface: type) -> None:
    assert isinstance(Harness().client, interface)
