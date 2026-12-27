# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One reply queue per process, each reply handed to the call waiting for it (ADR-0047 §6)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from tests.fakes.observability import RecordingLogger
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_reply import SurfaceReply
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.surface_reply_router_interface import (
    SurfaceReplyRouterInterface,
)
from vibey.infrastructure.engine.services.surface_reply_router import SurfaceReplyRouter

CODEC = SurfaceProtocolCodec()


def _reply(request_id: str) -> SurfaceReply:
    return SurfaceReply(
        request_id=request_id,
        op_id="op",
        status=ReplyStatus.OK,
        result="done",
        detail="",
        replayed=False,
        instance="lane-1",
        finished_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


async def _answer(
    client: InMemoryAmqpClient, queue: str, correlation_id: str | None, body: bytes | None = None
) -> None:
    if body is None:
        body = CODEC.reply_to_bytes(_reply(correlation_id or "none"))
    await client.publish("", queue, body, AmqpProperties(correlation_id=correlation_id))


def _router(
    client: InMemoryAmqpClient, logger: RecordingLogger | None = None
) -> SurfaceReplyRouter:
    return SurfaceReplyRouter(client, logger=logger or RecordingLogger())


async def test_router_satisfies_its_interface(memory_amqp: InMemoryAmqpClient) -> None:
    assert isinstance(_router(memory_amqp), SurfaceReplyRouterInterface)


async def test_reply_queue_is_declared_once_even_when_raced(
    memory_amqp: InMemoryAmqpClient,
) -> None:
    router = _router(memory_amqp)

    first, second = await asyncio.gather(router.reply_to(), router.reply_to())

    assert first == second == await router.reply_to() == "amq.gen-1"
    assert await memory_amqp.consumer_count(first) == 1
    # Declaring it again with these arguments is accepted; with any others it is refused.
    await memory_amqp.declare_queue(first, exclusive=True, auto_delete=True, durable=False)


async def test_a_reply_resolves_its_own_future(memory_amqp: InMemoryAmqpClient) -> None:
    router = _router(memory_amqp)
    queue = await router.reply_to()
    one, two = router.expect("one"), router.expect("two")

    await _answer(memory_amqp, queue, "two")

    assert two.done() and two.result() == _reply("two")
    assert not one.done()
    assert await memory_amqp.queue_depth(queue) == 0


@pytest.mark.parametrize("correlation_id", ["nobody", "forgotten", None])
async def test_an_unexpected_reply_is_dropped_and_completed(
    memory_amqp: InMemoryAmqpClient, correlation_id: str | None
) -> None:
    logger = RecordingLogger()
    router = _router(memory_amqp, logger)
    queue = await router.reply_to()
    waiting = router.expect("forgotten")
    router.forget("forgotten")
    router.forget("never-expected")

    await _answer(memory_amqp, queue, correlation_id)

    assert logger.events("debug") == ["surface.reply_unexpected"]
    assert logger.lines[0].fields == {"correlation_id": correlation_id}
    assert not waiting.done()
    await memory_amqp.cancel("ctag-1")
    assert await memory_amqp.queue_depth(queue) == 0


async def test_a_reply_for_a_caller_that_gave_up_is_unexpected(
    memory_amqp: InMemoryAmqpClient,
) -> None:
    logger = RecordingLogger()
    router = _router(memory_amqp, logger)
    queue = await router.reply_to()
    router.expect("late").cancel()

    await _answer(memory_amqp, queue, "late")

    assert logger.events("debug") == ["surface.reply_unexpected"]


async def test_a_malformed_reply_is_completed_and_logged_without_its_body(
    memory_amqp: InMemoryAmqpClient,
) -> None:
    logger = RecordingLogger()
    router = _router(memory_amqp, logger)
    queue = await router.reply_to()
    waiting = router.expect("one")

    await _answer(memory_amqp, queue, "one", b"secret-token " * 40)

    assert logger.events("warning") == ["surface.reply_malformed"]
    assert logger.lines[0].fields == {"body_bytes": 520}
    assert not waiting.done()
    assert await memory_amqp.queue_depth(queue) == 0


async def test_expecting_an_id_twice_is_refused(memory_amqp: InMemoryAmqpClient) -> None:
    router = _router(memory_amqp)
    router.expect("one")

    with pytest.raises(ValueError, match="already waiting for a reply to 'one'"):
        router.expect("one")


async def test_close_cancels_the_consumer_and_the_waiters(
    memory_amqp: InMemoryAmqpClient,
) -> None:
    router = _router(memory_amqp)
    queue = await router.reply_to()
    waiting = router.expect("one")

    await router.close()
    await router.close()

    assert waiting.cancelled()
    assert await memory_amqp.consumer_count(queue) == 0
    assert await router.reply_to() != queue  # a router used again starts afresh


async def test_close_without_a_queue_or_after_the_client_is_harmless(
    memory_amqp: InMemoryAmqpClient,
) -> None:
    unused = _router(memory_amqp)
    await unused.close()
    router = _router(memory_amqp)
    await router.reply_to()
    waiting = router.expect("one")
    await memory_amqp.close()

    await router.close()

    assert waiting.cancelled()
