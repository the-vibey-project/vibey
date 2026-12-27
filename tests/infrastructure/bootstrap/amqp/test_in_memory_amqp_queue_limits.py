# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`InMemoryAmqpClient` under `x-max-length`, `x-overflow` and `x-single-active-consumer`.

Where the broker's behaviour is not obvious (a returned message on a full queue, a limit of
zero, a refused argument), these state what RabbitMQ 4.3 was observed to do.
"""

from __future__ import annotations

import pytest

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)


class Inbox:
    def __init__(self) -> None:
        self.deliveries: list[AmqpDeliveryInterface] = []

    async def __call__(self, delivery: AmqpDeliveryInterface) -> None:
        self.deliveries.append(delivery)

    def bodies(self) -> list[bytes]:
        return [delivery.body for delivery in self.deliveries]


async def _send(client: InMemoryAmqpClient, queue: str, *bodies: bytes) -> None:
    for body in bodies:
        await client.publish("", queue, body, AmqpProperties())


async def _drain(client: InMemoryAmqpClient, queue: str) -> list[bytes]:
    bodies = []
    while (delivery := await client.get(queue)) is not None:
        bodies.append(delivery.body)
        await delivery.complete()
    return bodies


async def _bounded(
    client: InMemoryAmqpClient, limit: int, overflow: str | None = None, *, dlx: str = ""
) -> str:
    arguments: dict[str, object] = {"x-max-length": limit}
    if overflow is not None:
        arguments["x-overflow"] = overflow
    if dlx:
        arguments["x-dead-letter-exchange"] = dlx
    return await client.declare_queue("q", arguments=arguments)


async def _dead_letters(client: InMemoryAmqpClient) -> None:
    await client.declare_exchange("dlx", "fanout")
    await client.declare_queue("dead")
    await client.bind("dead", "dlx", "")


async def test_reject_publish_refuses_a_confirmed_publish_when_full() -> None:
    client = InMemoryAmqpClient()
    await _bounded(client, 2, "reject-publish")
    await _send(client, "q", b"1", b"2")

    with pytest.raises(AmqpPublishError) as refused:
        await _send(client, "q", b"3")

    assert str(refused.value) == "queue 'q' is full (x-max-length=2, x-overflow=reject-publish)"
    assert client.dropped == []
    assert await _drain(client, "q") == [b"1", b"2"]


async def test_reject_publish_drops_an_unconfirmed_publish_when_full() -> None:
    client = InMemoryAmqpClient()
    await _bounded(client, 0, "reject-publish")

    await client.publish("", "q", b"1", AmqpProperties(), mandatory=False, confirm=False)

    assert client.dropped == [("", "q", b"1", AmqpProperties())]
    assert await client.queue_depth("q") == 0


async def test_reject_publish_still_serves_the_other_queues() -> None:
    client = InMemoryAmqpClient()
    await client.declare_exchange("x", "fanout")
    await _bounded(client, 0, "reject-publish")
    await client.declare_queue("other")
    for queue in ("q", "other"):
        await client.bind(queue, "x", "")
    inbox = Inbox()
    await client.consume("other", prefetch=5, handler=inbox)

    with pytest.raises(AmqpPublishError, match="queue 'q' is full"):
        await client.publish("x", "k", b"1", AmqpProperties())

    assert inbox.bodies() == [b"1"]
    assert client.published == [("x", "k", b"1", AmqpProperties())]


async def test_max_length_counts_ready_messages_only() -> None:
    client = InMemoryAmqpClient()
    await _bounded(client, 1, "reject-publish")
    await _send(client, "q", b"1")
    held = await client.get("q")
    assert held is not None

    await _send(client, "q", b"2")  # the unsettled delivery does not count
    with pytest.raises(AmqpPublishError):
        await _send(client, "q", b"3")
    await held.complete()

    assert await client.queue_depth("q") == 1


async def test_reject_publish_takes_a_returned_message_over_the_limit() -> None:
    client = InMemoryAmqpClient()
    await _bounded(client, 1, "reject-publish")
    await _send(client, "q", b"1")
    held = await client.get("q")
    assert held is not None
    await _send(client, "q", b"2")

    await held.abandon()

    assert await _drain(client, "q") == [b"1", b"2"]


@pytest.mark.parametrize("overflow", [None, "drop-head"])
async def test_drop_head_dead_letters_the_oldest_with_its_key(overflow: str | None) -> None:
    client = InMemoryAmqpClient()
    await _dead_letters(client)
    await _bounded(client, 1, overflow, dlx="dlx")

    await _send(client, "q", b"1", b"2")

    dead = await client.get("dead")
    assert dead is not None and (dead.body, dead.routing_key) == (b"1", "q")
    assert await _drain(client, "q") == [b"2"]


async def test_drop_head_without_a_dead_letter_exchange_discards_the_oldest() -> None:
    client = InMemoryAmqpClient()
    await _bounded(client, 1)

    await _send(client, "q", b"1", b"2")

    assert await _drain(client, "q") == [b"2"]


async def test_drop_head_drops_a_returned_message_that_no_longer_fits() -> None:
    client = InMemoryAmqpClient()
    await _dead_letters(client)
    await _bounded(client, 1, dlx="dlx")
    await _send(client, "q", b"1")
    held = await client.get("q")
    assert held is not None
    await _send(client, "q", b"2")

    await held.abandon()

    assert await _drain(client, "q") == [b"2"]
    assert await _drain(client, "dead") == [b"1"]


@pytest.mark.parametrize("overflow", [None, "drop-head"])
async def test_a_waiting_consumer_takes_a_message_a_zero_length_queue_could_not_hold(
    overflow: str | None,
) -> None:
    client = InMemoryAmqpClient()
    await _bounded(client, 0, overflow)
    inbox = Inbox()
    await client.consume("q", prefetch=1, handler=inbox)

    await _send(client, "q", b"1", b"2")

    assert inbox.bodies() == [b"1"]  # the second found the consumer busy, and nowhere to wait
    assert await client.queue_depth("q") == 0


async def test_a_cycle_of_full_queues_ends_instead_of_going_round() -> None:
    client = InMemoryAmqpClient()
    for name, dlx in (("a", "to-b"), ("b", "to-a")):
        await client.declare_exchange(f"to-{name}", "fanout")
        await client.declare_queue(
            name, arguments={"x-max-length": 1, "x-dead-letter-exchange": dlx}
        )
        await client.bind(name, f"to-{name}", "")

    await _send(client, "a", b"1", b"2", b"3")

    assert await _drain(client, "a") == [b"3"]
    assert await _drain(client, "b") == [b"2"]


async def test_a_dead_letter_to_a_full_reject_publish_queue_is_discarded() -> None:
    client = InMemoryAmqpClient()
    await client.declare_exchange("dlx", "fanout")
    await client.declare_queue(
        "dead", arguments={"x-max-length": 0, "x-overflow": "reject-publish"}
    )
    await client.bind("dead", "dlx", "")
    await client.declare_queue("q", arguments={"x-dead-letter-exchange": "dlx"})
    await _send(client, "q", b"1")
    held = await client.get("q")
    assert held is not None

    await held.dead_letter()

    assert await client.queue_depth("dead") == 0


async def test_unsupported_overflow_is_refused_at_declare() -> None:
    client = InMemoryAmqpClient()

    with pytest.raises(AmqpError, match="unsupported x-overflow 'nonsense'"):
        await client.declare_queue("q", arguments={"x-overflow": "nonsense"})

    assert await client.queue_depth("q") is None


@pytest.mark.parametrize(
    "arguments",
    [
        {"x-max-length": -1},
        {"x-max-length": "2"},
        {"x-max-length": True},
        {"x-single-active-consumer": "yes"},
    ],
)
async def test_a_value_the_broker_would_refuse_is_refused_at_declare(
    arguments: dict[str, object],
) -> None:
    client = InMemoryAmqpClient()

    with pytest.raises(AmqpError, match="PRECONDITION_FAILED - invalid"):
        await client.declare_queue("q", arguments=arguments)

    assert await client.queue_depth("q") is None


async def _single_active(client: InMemoryAmqpClient) -> tuple[Inbox, str, Inbox]:
    await client.declare_queue("q", arguments={"x-single-active-consumer": True})
    first, second = Inbox(), Inbox()
    tag = await client.consume("q", prefetch=1, handler=first)
    await client.consume("q", prefetch=5, handler=second)
    return first, tag, second


async def test_single_active_consumer_pushes_to_the_first_only() -> None:
    client = InMemoryAmqpClient()
    first, _, second = await _single_active(client)

    await _send(client, "q", b"1", b"2")

    assert (first.bodies(), second.bodies()) == ([b"1"], [])
    assert await client.queue_depth("q") == 1


async def test_single_active_consumer_fails_over_on_cancel() -> None:
    client = InMemoryAmqpClient()
    first, tag, second = await _single_active(client)
    await _send(client, "q", b"1", b"2", b"3")

    await client.cancel(tag)

    assert (first.bodies(), second.bodies()) == ([b"1"], [b"2", b"3"])
    assert await first.deliveries[0].complete()  # what it held is still its to settle


async def test_single_active_consumer_fails_over_on_channel_close() -> None:
    client = InMemoryAmqpClient()
    _, tag, second = await _single_active(client)
    await _send(client, "q", b"1", b"2")

    await client.simulate_channel_close(tag)

    assert second.bodies() == [b"1", b"2"]
    assert [delivery.delivery_count for delivery in second.deliveries] == [1, 0]


@pytest.mark.parametrize(
    ("arguments", "handed_out"),
    [
        ({"x-queue-type": "quorum"}, 21),  # RabbitMQ's default limit is 20
        ({"x-queue-type": "quorum", "x-delivery-limit": -1}, 30),
        ({"x-queue-type": "quorum", "x-delivery-limit": 2}, 3),
        ({}, 30),  # a classic queue has no delivery limit
    ],
)
async def test_an_abandoned_delivery_counts_toward_the_queues_limit(
    arguments: dict[str, object], handed_out: int
) -> None:
    client = InMemoryAmqpClient()
    await client.declare_queue("work", arguments=arguments)
    await client.publish("", "work", b"x", AmqpProperties())

    seen = 0
    for _ in range(30):
        delivery = await client.get("work")
        if delivery is None:
            break
        seen += 1
        await delivery.abandon()

    assert seen == handed_out
