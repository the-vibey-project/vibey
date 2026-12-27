# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory broker behaves as the broker the real client will talk to."""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_exclusive_consumer_refused import (
    AmqpExclusiveConsumerRefused,
)
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)

PROPS = AmqpProperties(message_id="m")


class Inbox:
    """A handler that keeps what it was pushed."""

    def __init__(self) -> None:
        self.deliveries: list[AmqpDeliveryInterface] = []

    async def __call__(self, delivery: AmqpDeliveryInterface) -> None:
        self.deliveries.append(delivery)

    def bodies(self) -> list[bytes]:
        return [delivery.body for delivery in self.deliveries]


async def _queue(
    client: InMemoryAmqpClient,
    name: str,
    exchange: str = "jobs",
    key: str = "k",
    kind: str = "direct",
    arguments: Mapping[str, object] | None = None,
) -> str:
    await client.declare_exchange(exchange, kind)
    await client.declare_queue(name, arguments=arguments)
    await client.bind(name, exchange, key)
    return name


async def _send(client: InMemoryAmqpClient, *bodies: bytes, key: str = "k") -> None:
    for body in bodies:
        await client.publish("jobs", key, body, PROPS)


async def _take(client: InMemoryAmqpClient, queue: str) -> AmqpDeliveryInterface:
    delivery = await client.get(queue)
    assert delivery is not None
    return delivery


async def test_direct_and_fanout_routing() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "a", key="a")
    await _queue(client, "b", key="b")
    await _queue(client, "x", exchange="all", kind="fanout")
    await _queue(client, "y", exchange="all", kind="fanout")

    await client.publish("jobs", "a", b"direct", PROPS)
    await client.publish("all", "ignored", b"fan", PROPS)

    assert (await _take(client, "a")).body == b"direct"
    assert await client.get("b") is None
    assert (await _take(client, "x")).body == b"fan"
    assert (await _take(client, "y")).body == b"fan"


@pytest.mark.parametrize(
    ("pattern", "key", "matches"),
    [
        ("job.*", "job.a", True),
        ("job.*", "job.a.b", False),
        ("job.*", "job", False),
        ("*.job.#", "w1s.job.a", True),
        ("*.job.#", "x.job", True),
        ("#", "anything.at.all", True),
    ],
)
async def test_topic_routing_matches_star_and_hash(pattern: str, key: str, matches: bool) -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q", exchange="t", key=pattern, kind="topic")

    await client.publish("t", key, b"m", PROPS, mandatory=False)

    assert (await client.get("q") is not None) is matches


async def test_a_queue_bound_twice_gets_one_copy() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q", exchange="t", key="#", kind="topic")
    await client.bind("q", "t", "#")
    await client.bind("q", "t", "a")

    await client.publish("t", "a", b"once", PROPS)

    assert await client.get("q") is not None
    assert await client.get("q") is None


async def test_prefetch_bounds_unsettled_pushes() -> None:
    client, inbox = InMemoryAmqpClient(), Inbox()
    await _queue(client, "q")
    await client.consume("q", prefetch=2, handler=inbox)

    await _send(client, b"1", b"2", b"3")
    assert inbox.bodies() == [b"1", b"2"]

    assert await inbox.deliveries[0].complete()
    assert inbox.bodies() == [b"1", b"2", b"3"]
    with pytest.raises(ValueError, match="prefetch must be at least 1"):
        await client.consume("q", prefetch=0, handler=inbox)


async def test_a_handler_that_settles_inline_drains_the_queue_in_order() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")
    await _send(client, b"1", b"2", b"3")
    seen: list[bytes] = []

    async def complete(delivery: AmqpDeliveryInterface) -> None:
        seen.append(delivery.body)
        await delivery.complete()

    await client.consume("q", prefetch=1, handler=complete)

    assert seen == [b"1", b"2", b"3"]


async def test_abandon_requeues_at_head_and_counts() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")
    await _send(client, b"A", b"B")

    first = await _take(client, "q")
    assert (first.delivery_count, first.redelivered) == (0, False)
    assert "x-delivery-count" not in first.properties.headers
    assert await first.abandon()

    again = await _take(client, "q")
    assert again.body == b"A"
    assert (again.delivery_count, again.redelivered) == (1, True)
    assert again.properties.headers["x-delivery-count"] == 1


async def test_delivery_limit_dead_letters_with_the_routing_key() -> None:
    client = InMemoryAmqpClient()
    limited = {"x-delivery-limit": 1, "x-dead-letter-exchange": "dlx"}
    await _queue(client, "work", arguments=limited)
    await _queue(client, "dead", exchange="dlx", key="#", kind="topic")
    await _send(client, b"m")

    await (await _take(client, "work")).abandon()
    await (await _take(client, "work")).abandon()

    assert await client.get("work") is None
    buried = await _take(client, "dead")
    assert (buried.routing_key, buried.delivery_count) == ("k", 0)
    assert len(client.published) == 1


async def test_dead_letter_routes_to_the_dlx_or_drops() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "work", arguments={"x-dead-letter-exchange": "dlx"})
    await _queue(client, "plain", key="p")
    await _queue(client, "lost", key="l", arguments={"x-dead-letter-exchange": "nowhere"})
    await _queue(client, "dead", exchange="dlx")
    await _send(client, b"m")
    await _send(client, b"p", key="p")
    await _send(client, b"l", key="l")

    for name in ("work", "plain", "lost"):
        assert await (await _take(client, name)).dead_letter()

    assert (await _take(client, "dead")).body == b"m"
    assert await client.get("dead") is None
    assert await client.get("plain") is None


async def test_channel_close_returns_unsettled_deliveries() -> None:
    client, inbox = InMemoryAmqpClient(), Inbox()
    await _queue(client, "q")
    tag = await client.consume("q", prefetch=2, handler=inbox)
    await _send(client, b"1", b"2", b"3")

    await client.simulate_channel_close(tag)

    returned = [await _take(client, "q") for _ in range(3)]
    assert [(d.body, d.delivery_count) for d in returned] == [(b"1", 1), (b"2", 1), (b"3", 0)]
    assert not await inbox.deliveries[0].complete()
    with pytest.raises(AmqpError, match="no consumer 'nope'"):
        await client.simulate_channel_close("nope")


async def test_cancel_stops_pushes_but_held_deliveries_still_settle() -> None:
    client, inbox = InMemoryAmqpClient(), Inbox()
    await _queue(client, "q")
    tag = await client.consume("q", prefetch=5, handler=inbox)
    await _send(client, b"held")

    await client.cancel(tag)
    await client.cancel("nope")
    await _send(client, b"later")

    assert inbox.bodies() == [b"held"]
    assert await inbox.deliveries[0].complete()


async def test_expire_moves_ttl_messages_to_the_dlx() -> None:
    client = InMemoryAmqpClient()
    ttl = {"x-message-ttl": 1000, "x-dead-letter-exchange": "back"}
    await _queue(client, "wait", arguments=ttl)
    await _queue(client, "ready", exchange="back")
    await _send(client, b"1", b"2")

    await client.expire("wait")

    assert await client.get("wait") is None
    assert [(await _take(client, "ready")).body for _ in range(2)] == [b"1", b"2"]
    with pytest.raises(AmqpError, match="has no x-message-ttl"):
        await client.expire("ready")


async def test_unroutable_mandatory_publish_raises() -> None:
    client = InMemoryAmqpClient()
    await client.declare_exchange("jobs", "direct")

    with pytest.raises(AmqpPublishError, match="^NO_ROUTE"):
        await client.publish("jobs", "k", b"m", PROPS)
    assert client.published == []
    await client.publish("jobs", "k", b"m", PROPS, mandatory=False)

    assert client.published == [("jobs", "k", b"m", PROPS)]


async def test_unknown_exchange_or_queue_is_not_found() -> None:
    client, inbox = InMemoryAmqpClient(), Inbox()
    await client.declare_queue("q")

    with pytest.raises(AmqpPublishError, match="^NOT_FOUND - no exchange"):
        await client.publish("ghost", "k", b"m", PROPS, mandatory=False)
    with pytest.raises(AmqpError, match="^NOT_FOUND - no exchange"):
        await client.bind("q", "ghost", "k")
    with pytest.raises(AmqpError, match="^NOT_FOUND - no queue"):
        await client.bind("ghost", "ghost", "k")
    with pytest.raises(AmqpError, match="^NOT_FOUND - no queue"):
        await client.consume("ghost", prefetch=1, handler=inbox)
    with pytest.raises(AmqpError, match="^NOT_FOUND - no queue"):
        await client.get("ghost")
    with pytest.raises(AmqpError, match="^NOT_FOUND - no queue"):
        await client.expire("ghost")


async def test_redeclaring_with_other_arguments_is_refused() -> None:
    client = InMemoryAmqpClient()
    await client.declare_exchange("e", "topic")
    await client.declare_exchange("e", "topic")
    assert await client.declare_queue("q") == "q"
    assert await client.declare_queue("q", arguments={}) == "q"

    with pytest.raises(AmqpError, match="^PRECONDITION_FAILED - exchange 'e'"):
        await client.declare_exchange("e", "direct")
    with pytest.raises(AmqpError, match="^PRECONDITION_FAILED - queue 'q'"):
        await client.declare_queue("q", durable=False)
    with pytest.raises(ValueError, match="direct, topic or fanout"):
        await client.declare_exchange("h", "headers")
    assert await client.declare_queue("") == "amq.gen-1"
    assert await client.declare_queue("") == "amq.gen-2"


@pytest.mark.parametrize("settle", ["complete", "abandon", "dead_letter"])
async def test_settling_twice_returns_false(settle: str) -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")
    await _send(client, b"m")
    delivery = await _take(client, "q")

    assert await getattr(delivery, settle)() is True
    assert await getattr(delivery, settle)() is False


async def test_get_takes_one_message_without_auto_ack() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")
    assert await client.get("q") is None
    await _send(client, b"head", b"tail")

    taken = await _take(client, "q")
    assert taken.body == b"head"
    await taken.abandon()

    assert (await _take(client, "q")).body == b"head"


async def test_a_failing_handler_leaves_its_delivery_unsettled() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")

    async def fail(delivery: AmqpDeliveryInterface) -> None:
        raise RuntimeError("boom")

    tag = await client.consume("q", prefetch=1, handler=fail)
    with pytest.raises(RuntimeError, match="boom"):
        await _send(client, b"m")
    assert client.published != []

    await client.simulate_channel_close(tag)

    assert (await _take(client, "q")).delivery_count == 1


async def test_a_closed_client_refuses_work_until_reconnected() -> None:
    client, inbox = InMemoryAmqpClient(), Inbox()
    await _queue(client, "q")
    await client.consume("q", prefetch=1, handler=inbox)
    await _send(client, b"held", b"got")
    pulled = await _take(client, "q")

    await client.close()
    await client.close()

    with pytest.raises(AmqpNotConnected, match="call connect"):
        await _send(client, b"no")
    assert not await inbox.deliveries[0].complete()
    assert not await pulled.complete()
    await client.connect()
    returned = [await _take(client, "q") for _ in range(2)]
    assert sorted((d.body, d.delivery_count) for d in returned) == [(b"got", 1), (b"held", 1)]


async def test_pushes_and_settles_feed_the_heartbeat() -> None:
    Heartbeat.reset_state()
    client, inbox = InMemoryAmqpClient(), Inbox()
    await _queue(client, "q")
    await client.consume("q", prefetch=1, handler=inbox)
    await _send(client, b"m")

    await inbox.deliveries[0].complete()

    snapshot = Heartbeat.metrics_snapshot()
    assert snapshot["last_consumer_iteration_age_seconds"] is not None
    assert snapshot["last_sb_settle_age_seconds"] is not None


async def test_the_client_and_its_deliveries_satisfy_their_interfaces() -> None:
    client = InMemoryAmqpClient()
    await client.connect()
    await _queue(client, "q")
    await _send(client, b"m")

    assert isinstance(client, AmqpClientInterface)
    assert isinstance(await _take(client, "q"), AmqpDeliveryInterface)


async def test_consumer_count_follows_consume_and_cancel() -> None:
    client = InMemoryAmqpClient()
    assert await client.consumer_count("q") is None
    await client.declare_queue("q")
    assert await client.consumer_count("q") == 0
    tag = await client.consume("q", prefetch=1, handler=Inbox())
    assert await client.consumer_count("q") == 1
    await client.cancel(tag)
    assert await client.consumer_count("q") == 0
    await client.close()
    with pytest.raises(AmqpNotConnected):
        await client.consumer_count("q")


async def test_the_default_exchange_routes_to_the_queue_the_key_names() -> None:
    client = InMemoryAmqpClient()
    await client.declare_queue("q")
    await client.declare_queue("other")
    await client.publish("", "q", b"reply", PROPS)
    delivery = await client.get("q")
    assert delivery is not None and delivery.body == b"reply"
    assert await client.get("other") is None
    with pytest.raises(AmqpPublishError, match="NO_ROUTE"):
        await client.publish("", "nobody", b"", PROPS)
    await client.publish("", "nobody", b"", PROPS, mandatory=False)


async def test_server_named_queues_are_unique() -> None:
    client = InMemoryAmqpClient()
    first = await client.declare_queue("", exclusive=True, auto_delete=True)
    second = await client.declare_queue("", exclusive=True, auto_delete=True)
    assert first and second and first != second


def test_both_clients_can_be_asked_for_a_consumer_count() -> None:
    real = AmqpClient(AmqpSettings("amqp://x/"))
    for client in (real, InMemoryAmqpClient()):
        assert isinstance(client, AmqpClientInterface)
        assert callable(client.consumer_count)
    assert "consumer_count" in AmqpClientInterface.__dict__


async def test_queue_depth_counts_ready_messages_only() -> None:
    client = InMemoryAmqpClient()
    await client.declare_exchange("jobs", "direct")
    await client.declare_queue("q")
    await client.bind("q", "jobs", "k")
    assert await client.queue_depth("q") == 0
    for body in (b"1", b"2", b"3"):
        await client.publish("jobs", "k", body, PROPS)
    assert await client.queue_depth("q") == 3
    first = await client.get("q")
    assert first is not None
    assert await client.queue_depth("q") == 2
    await first.abandon()
    assert await client.queue_depth("q") == 3
    second = await client.get("q")
    assert second is not None
    await second.complete()
    assert await client.queue_depth("q") == 2


async def test_queue_depth_of_an_undeclared_queue_is_none() -> None:
    client = InMemoryAmqpClient()
    assert await client.queue_depth("q") is None
    await client.close()
    with pytest.raises(AmqpNotConnected):
        await client.queue_depth("q")


async def test_an_exclusive_consumer_refuses_a_second_exclusive_one() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")
    first, late = Inbox(), Inbox()
    await client.consume("q", prefetch=5, handler=first, exclusive=True)

    with pytest.raises(AmqpExclusiveConsumerRefused) as raised:
        await client.consume("q", prefetch=5, handler=late, exclusive=True)

    assert raised.value.queue == "q"
    assert isinstance(raised.value, AmqpError)
    assert str(raised.value) == (
        "queue 'q' refused the consumer: it is, or would be, consumed exclusively"
    )
    await _send(client, b"1", b"2")
    assert (first.bodies(), late.bodies()) == ([b"1", b"2"], [])


async def test_an_exclusive_consumer_is_refused_beside_a_plain_one() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")
    await client.consume("q", prefetch=1, handler=Inbox())

    with pytest.raises(AmqpExclusiveConsumerRefused):
        await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)


async def test_a_plain_consumer_is_accepted_beside_an_exclusive_one_as_the_broker_does() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")
    await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)

    assert await client.consume("q", prefetch=1, handler=Inbox())


async def test_cancelling_or_closing_the_exclusive_consumer_frees_the_queue() -> None:
    client = InMemoryAmqpClient()
    await _queue(client, "q")
    tag = await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)
    await client.cancel(tag)
    tag = await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)
    await client.simulate_channel_close(tag)

    assert await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)


async def test_default_exchange_routes_by_queue_name() -> None:
    client = InMemoryAmqpClient()
    for name in ("q", "other"):
        await client.declare_queue(name)

    await client.publish("", "q", b"confirmed", AmqpProperties())
    await client.publish("", "q", b"sent", AmqpProperties(), mandatory=False, confirm=False)

    assert await client.queue_depth("q") == 2
    assert await client.queue_depth("other") == 0
    assert client.dropped == []
    with pytest.raises(AmqpPublishError, match="NO_ROUTE"):
        await client.publish("", "nope", b"x", AmqpProperties())


async def test_unconfirmed_unroutable_publish_is_dropped_not_raised() -> None:
    client = InMemoryAmqpClient()
    properties = AmqpProperties(message_id="m")

    await client.publish("", "nope", b"x", properties, mandatory=False, confirm=False)

    assert client.dropped == [("", "nope", b"x", properties)]
    assert client.published == client.dropped


async def test_unconfirmed_publish_to_a_missing_exchange_is_dropped_too() -> None:
    client = InMemoryAmqpClient()

    await client.publish("gone", "k", b"x", AmqpProperties(), mandatory=False, confirm=False)

    assert client.dropped == [("gone", "k", b"x", AmqpProperties())]


async def test_unconfirmed_mandatory_publish_is_refused() -> None:
    client = InMemoryAmqpClient()
    await client.declare_queue("q")

    with pytest.raises(ValueError, match="an unconfirmed publish cannot be mandatory"):
        await client.publish("", "q", b"x", AmqpProperties(), confirm=False)

    assert client.published == [] and client.dropped == []
    assert await client.queue_depth("q") == 0


async def test_the_default_exchange_cannot_be_declared() -> None:
    client = InMemoryAmqpClient()

    with pytest.raises(AmqpError, match="the default exchange cannot be declared"):
        await client.declare_exchange("", "direct")


async def test_a_deleted_queue_and_exchange_are_gone() -> None:
    client = InMemoryAmqpClient()
    await client.declare_exchange("x", "direct")
    await client.declare_queue("q")
    await client.bind("q", "x", "k")

    async def take(delivery: AmqpDeliveryInterface) -> None:
        await delivery.complete()

    async def hold(delivery: AmqpDeliveryInterface) -> None:
        return None

    await client.consume("q", prefetch=1, handler=take)
    await client.declare_queue("kept")
    await client.consume("kept", prefetch=1, handler=take)
    # Unsettled on the deleted queue and on another: only the first is forgotten.
    for name in ("held", "also-held"):
        await client.declare_queue(name)
        await client.consume(name, prefetch=1, handler=hold)
        await client.publish("", name, b"", AmqpProperties())

    await client.delete_queue("q")
    await client.delete_queue("held")
    assert await client.consumer_count("kept") == 1
    await client.delete_queue("never-declared")
    await client.declare_queue("q")

    assert await client.consumer_count("q") == 0
    with pytest.raises(AmqpPublishError, match="NO_ROUTE"):
        await client.publish("x", "k", b"", AmqpProperties())
    await client.delete_exchange("x")
    await client.delete_exchange("x")
    with pytest.raises(AmqpPublishError, match="NOT_FOUND"):
        await client.publish("x", "k", b"", AmqpProperties())
