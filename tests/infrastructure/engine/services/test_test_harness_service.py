# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The harness service over the in-memory broker (#738, 8.e)."""

import asyncio
import dataclasses
from pathlib import Path
from uuid import uuid4

from tests.fakes.harness_fakes import InMemoryTestRunStore
from tests.fakes.harness_instance import ScriptedHarnessInstance
from tests.fakes.harness_requests import FixedRequestBuilder
from tests.fakes.observability import RecordingLogger
from tests.fakes.system import FakeClock
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services import test_harness_service as svc
from vibey.infrastructure.engine.services.interfaces import (
    test_harness_service_interface as svc_interface,
)
from vibey.infrastructure.engine.services.test_harness_names import TestHarnessNames
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings
from vibey.infrastructure.engine.services.test_harness_topology import TestHarnessTopology

CODEC = TestHarnessCodec()
NAMES = TestHarnessNames(prefix="vibey", instance="memory")


class DeafRequester(InMemoryAmqpClient):
    """A broker that refuses the reply publish: the requester has gone."""

    async def publish(
        self,
        exchange: str,
        routing_key: str,
        body: bytes,
        properties: AmqpProperties,
        *,
        mandatory: bool = True,
        confirm: bool = True,
    ) -> None:
        if not exchange:
            raise RuntimeError("requester gone")
        await super().publish(
            exchange, routing_key, body, properties, mandatory=mandatory, confirm=confirm
        )


class Harness:
    def __init__(
        self,
        *,
        client: InMemoryAmqpClient | None = None,
        instance: ScriptedHarnessInstance | None = None,
        interval: int = 3600,
    ) -> None:
        self.client = client or InMemoryAmqpClient()
        self.instance = instance or ScriptedHarnessInstance()
        self.store = InMemoryTestRunStore()
        self.logger = RecordingLogger()
        settings = dataclasses.replace(
            TestHarnessSettings.from_sources(None, {"HOME": "/memory"}, hostname="memory"),
            reconcile_interval_seconds=interval,
        )
        self.service = svc.TestHarnessService(
            client=self.client,
            names=NAMES,
            topology=TestHarnessTopology(client=self.client, names=NAMES, settings=settings),
            instance=self.instance,
            codec=CODEC,
            store=self.store,
            clock=FakeClock(),
            settings=settings,
            logger=self.logger,
        )

    async def reply_queue(self) -> str:
        return await self.client.declare_queue("reply", durable=False)

    async def send(
        self, body: bytes, *, reply_to: str | None = "reply", message_id: str = "m1"
    ) -> None:
        await self.client.publish(
            NAMES.exchange(),
            NAMES.routing_key(),
            body,
            AmqpProperties(message_id=message_id, reply_to=reply_to),
        )


async def built_request():
    return await FixedRequestBuilder(command=("pytest",)).build(
        cwd=Path("/memory/repo"), argv=(), gates=(), fresh=False, grant=False, environ={}
    )


async def test_handles_replies_and_completes() -> None:
    harness = Harness()
    await harness.service.start()
    await harness.reply_queue()
    request = await built_request()

    await harness.send(CODEC.to_bytes(request))

    reply = await harness.client.get("reply")
    assert reply is not None
    assert reply.properties.correlation_id == str(request.request_id)
    assert reply.properties.type == "test.result"
    assert CODEC.from_bytes(reply.body).request_id == request.request_id
    assert await harness.client.queue_depth(NAMES.request_queue()) == 0
    assert await harness.client.queue_depth(NAMES.dead_queue()) == 0
    await harness.service.stop(grace_seconds=1)


async def test_dead_letter_outcome_moves_the_message() -> None:
    passed = await ScriptedHarnessInstance().handle(await built_request())
    timed_out = dataclasses.replace(passed, outcome=TestOutcome.CRASHED)
    harness = Harness(instance=ScriptedHarnessInstance([timed_out]))
    await harness.service.start()
    await harness.reply_queue()

    await harness.send(CODEC.to_bytes(await built_request()))

    assert await harness.client.queue_depth(NAMES.dead_queue()) == 1
    await harness.service.stop(grace_seconds=1)


async def test_malformed_and_wrong_kind_requests_are_dead_lettered_and_logged() -> None:
    harness = Harness()
    await harness.service.start()
    result = await ScriptedHarnessInstance().handle(await built_request())

    await harness.send(b"not json", message_id="bad")
    await harness.send(CODEC.to_bytes(result), message_id="answer")

    assert await harness.client.queue_depth(NAMES.dead_queue()) == 2
    assert [line.fields["message_id"] for line in harness.logger.lines] == ["bad", "answer"]
    assert harness.instance.handled == []
    await harness.service.stop(grace_seconds=1)


async def test_missing_reply_to_is_skipped() -> None:
    harness = Harness()
    await harness.service.start()

    await harness.send(CODEC.to_bytes(await built_request()), reply_to=None)

    assert len(harness.client.published) == 1
    assert await harness.client.queue_depth(NAMES.request_queue()) == 0
    await harness.service.stop(grace_seconds=1)


async def test_a_failed_reply_is_logged_not_raised() -> None:
    harness = Harness(client=DeafRequester())
    await harness.service.start()

    await harness.send(CODEC.to_bytes(await built_request()))

    assert harness.logger.events("warning") == ["test_harness_reply_failed"]
    assert await harness.client.queue_depth(NAMES.request_queue()) == 0
    await harness.service.stop(grace_seconds=1)


async def test_reconcile_records_an_unrecorded_dead_message_once() -> None:
    harness = Harness()
    await harness.service.start()
    await harness.reply_queue()
    request = await built_request()
    properties = AmqpProperties(reply_to="reply")
    await harness.client.publish("", NAMES.dead_queue(), CODEC.to_bytes(request), properties)
    await harness.client.publish("", NAMES.dead_queue(), CODEC.to_bytes(request), properties)
    await harness.client.publish("", NAMES.dead_queue(), b"junk", AmqpProperties(message_id="j"))

    assert await harness.service.reconcile() == 3

    (letter,) = harness.store.dead_letters()
    assert letter.outcome is TestOutcome.CRASHED
    answer = harness.store.answer(request.request_id)
    assert answer.status is AnswerStatus.EXECUTED
    assert (answer.key, answer.run_id) == ("unkeyed", letter.run_id)
    assert await harness.client.queue_depth("reply") == 1
    assert len(harness.store.malformed()) == 1
    assert await harness.client.queue_depth(NAMES.dead_queue()) == 0
    await harness.service.stop(grace_seconds=1)


async def test_reconcile_runs_on_its_interval_and_survives_a_failure() -> None:
    harness = Harness(interval=0)
    await harness.service.start()
    await harness.client.delete_queue(NAMES.dead_queue())
    async with asyncio.timeout(5):
        while "test_harness_reconcile_failed" not in harness.logger.events("error"):
            await asyncio.sleep(0)
    await harness.client.declare_queue(NAMES.dead_queue(), arguments={"x-queue-type": "quorum"})
    await harness.client.publish("", NAMES.dead_queue(), b"junk", AmqpProperties())
    async with asyncio.timeout(5):
        while not harness.store.malformed():
            await asyncio.sleep(0)
    await harness.service.stop(grace_seconds=1)
    assert len(harness.store.malformed()) == 1


async def test_stop_waits_for_a_run_inside_the_grace_then_abandons_and_requeues() -> None:
    harness = Harness(instance=ScriptedHarnessInstance(block_until_abandoned=True))
    await harness.service.start()
    sending = asyncio.create_task(harness.send(CODEC.to_bytes(await built_request())))
    await harness.instance.started.wait()

    await harness.service.stop(grace_seconds=0)
    await sending

    assert harness.instance.abandoned == 1
    assert await harness.client.queue_depth(NAMES.request_queue()) == 1
    redelivered = await harness.client.get(NAMES.request_queue())
    assert redelivered is not None and redelivered.delivery_count == 1
    assert harness.store.answer(uuid4()) is None


async def test_stop_lets_a_run_that_finishes_inside_the_grace_settle() -> None:
    harness = Harness(instance=ScriptedHarnessInstance(block_until_abandoned=True))
    await harness.service.start()
    sending = asyncio.create_task(harness.send(CODEC.to_bytes(await built_request())))
    await harness.instance.started.wait()
    stopping = asyncio.create_task(harness.service.stop(grace_seconds=5))
    await asyncio.sleep(0)
    harness.instance.release()

    await stopping
    await sending

    assert harness.instance.abandoned == 0


async def test_stop_before_start_is_harmless_and_the_service_satisfies_its_interface() -> None:
    service = Harness().service
    await service.stop(grace_seconds=0)
    assert isinstance(service, svc_interface.TestHarnessServiceInterface)
