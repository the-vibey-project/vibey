# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`AmqpClient` and `AmqpDelivery` against a fake aio-pika connection: no broker."""

from __future__ import annotations

import asyncio

import pytest
from aio_pika import exceptions as amqp_exceptions
from aiormq.exceptions import ChannelLockedResource
from pamqp import commands

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_exclusive_consumer_refused import (
    AmqpExclusiveConsumerRefused,
)
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.amqp_delivery import AmqpDelivery
from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)


class FakeIncomingMessage:
    def __init__(self, **values: object) -> None:
        self.body = b"{}"
        self.headers: dict[str, object] | None = {}
        self.routing_key: str | None = "k"
        self.redelivered: bool | None = False
        self.message_id: str | None = "m"
        self.correlation_id: str | None = "c"
        self.reply_to: str | None = "r"
        self.type: str | None = "t"
        self.content_type: str | None = "text/plain"
        self.delivery_mode: int | None = 1
        self.priority: int | None = 3
        self.calls: list[str] = []
        self.processed = False
        self.failure: Exception | None = None
        self.__dict__.update(values)

    def _settle(self, call: str) -> None:
        if self.failure is not None:
            raise self.failure
        self.calls.append(call)
        self.processed = True

    async def ack(self) -> None:
        self._settle("ack")

    async def nack(self, requeue: bool = True) -> None:
        self._settle(f"nack requeue={requeue}")

    async def reject(self, requeue: bool = False) -> None:
        self._settle(f"reject requeue={requeue}")


class FakeExchange:
    def __init__(self) -> None:
        self.sent: list[tuple[object, str, bool, float]] = []
        self.answer: object = commands.Basic.Ack(delivery_tag=1)

    async def publish(
        self, message: object, routing_key: str, *, mandatory: bool, timeout: float
    ) -> object:
        self.sent.append((message, routing_key, mandatory, timeout))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class FakeQueue:
    def __init__(self, name: str, consumers: int = 3) -> None:
        self.name = name
        self.bound: list[tuple[str, str]] = []
        self.callback = None
        self.cancelled: list[str] = []
        self.cancel_failure: Exception | None = None
        self.got: list[tuple[bool, bool]] = []
        self.waiting: FakeIncomingMessage | None = None
        self.declaration_result = commands.Queue.DeclareOk(
            queue=name, consumer_count=consumers, message_count=7
        )

    async def bind(self, exchange: str, routing_key: str) -> None:
        self.bound.append((exchange, routing_key))

    async def consume(self, callback: object) -> str:
        self.callback = callback
        return f"ctag-{id(self)}"

    async def cancel(self, tag: str) -> None:
        self.cancelled.append(tag)
        if self.cancel_failure is not None:
            raise self.cancel_failure

    async def get(self, *, no_ack: bool, fail: bool) -> FakeIncomingMessage | None:
        self.got.append((no_ack, fail))
        return self.waiting


class FakeChannel:
    def __init__(self, keywords: dict[str, object]) -> None:
        self.keywords = keywords
        self.exchanges: list[tuple[str, str, bool]] = []
        self.declared: list[tuple[str, dict[str, object]]] = []
        self.fetched: list[tuple[str, bool]] = []
        self.queues: dict[str, FakeQueue] = {}
        self.exchange = FakeExchange()
        self.default_exchange = FakeExchange()
        self.prefetch = 0
        self.closed = False
        self.refuse: Exception | None = None
        self.missing = False
        self.close_failure: Exception | None = None
        self.consumers = 3
        self.locked = False
        self.vanished = False
        self.deleted: list[str] = []
        self.delete_failure: Exception | None = None
        self.steps: list[str] = []

    async def declare_exchange(self, name: str, kind: str, *, durable: bool) -> None:
        if self.refuse is not None:
            raise self.refuse
        self.exchanges.append((name, kind, durable))

    async def declare_queue(self, name: str, **keywords: object) -> FakeQueue:
        if self.refuse is not None:
            raise self.refuse
        self.declared.append((name, keywords))
        if keywords.get("passive") and self.missing:
            raise amqp_exceptions.ChannelNotFoundEntity(f"no queue {name!r}")
        if keywords.get("exclusive"):
            if self.locked:
                raise ChannelLockedResource("RESOURCE_LOCKED")
            self.steps.append(f"lock {name}")
        name = name or "amq.gen-x"
        return self.queues.setdefault(name, FakeQueue(name, self.consumers))

    async def get_exchange(self, name: str, *, ensure: bool) -> FakeExchange:
        return self.exchange

    async def get_queue(self, name: str, *, ensure: bool) -> FakeQueue:
        self.fetched.append((name, ensure))
        self.steps.append(f"fetch {name}")
        if ensure and (self.missing or self.vanished):
            raise amqp_exceptions.ChannelNotFoundEntity(f"no queue {name!r}")
        return self.queues.setdefault(name, FakeQueue(name))

    async def queue_delete(self, name: str) -> None:
        if self.delete_failure is not None:
            raise self.delete_failure
        self.deleted.append(name)

    async def exchange_delete(self, name: str) -> None:
        self.deleted.append(f"exchange:{name}")

    async def set_qos(self, *, prefetch_count: int) -> None:
        self.prefetch = prefetch_count

    async def close(self) -> None:
        self.closed = True
        if self.close_failure is not None:
            raise self.close_failure


class FakeConnection:
    def __init__(self) -> None:
        self.channels: list[FakeChannel] = []
        self.closed = False
        self.channel_failure: Exception | None = None
        self.queues_are_missing = False
        self.close_failure: Exception | None = None
        self.consumers = 3
        self.locked = False
        self.vanished = False

    async def channel(self, **keywords: object) -> FakeChannel:
        if self.channel_failure is not None:
            raise self.channel_failure
        channel = FakeChannel(keywords)
        channel.missing = self.queues_are_missing
        channel.close_failure = self.close_failure
        channel.consumers = self.consumers
        channel.locked = self.locked
        channel.vanished = self.vanished
        self.channels.append(channel)
        return channel

    async def close(self) -> None:
        self.closed = True


class FakeConnector:
    def __init__(self) -> None:
        self.urls: list[str] = []
        self.connections: list[FakeConnection] = []
        self.channel_failure: Exception | None = None

    async def __call__(self, url: str) -> FakeConnection:
        self.urls.append(url)
        await asyncio.sleep(0)  # a real connect yields, so two first calls can race
        connection = FakeConnection()
        connection.channel_failure = self.channel_failure
        self.connections.append(connection)
        return connection


def _client(
    connector: FakeConnector, url: str = "amqp://vibey:s3cret@broker:5672/%2F"
) -> AmqpClient:
    return AmqpClient(AmqpSettings(url), connector=connector)


class Inbox:
    def __init__(self) -> None:
        self.deliveries: list[AmqpDeliveryInterface] = []

    async def __call__(self, delivery: AmqpDeliveryInterface) -> None:
        self.deliveries.append(delivery)


@pytest.fixture
def connector() -> FakeConnector:
    return FakeConnector()


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "amqp://vibey:s3cret@broker:5672/%2F",
            "amqp://vibey:s3cret@broker:5672/%2F?name=vibey&heartbeat=60",
        ),
        ("amqp://b/?heartbeat=5&x=1", "amqp://b/?x=1&name=vibey&heartbeat=60"),
    ],
)
async def test_connect_names_the_connection_and_heartbeat_in_the_url(
    connector: FakeConnector, url: str, expected: str
) -> None:
    client = _client(connector, url)
    await client.connect()
    await client.connect()
    assert connector.urls == [expected]
    assert connector.connections[0].channels[0].keywords == {
        "publisher_confirms": True,
        "on_return_raises": True,
    }


async def test_two_first_calls_open_one_connection(connector: FakeConnector) -> None:
    client = _client(connector)
    await asyncio.gather(client.connect(), client.connect())
    assert len(connector.connections) == 1


async def test_a_first_call_connects_lazily_and_a_closed_client_refuses(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    await client.declare_exchange("jobs", "topic")
    await client.close()
    assert connector.connections[0].closed
    with pytest.raises(AmqpNotConnected, match="call connect"):
        await client.publish("jobs", "k", b"", AmqpProperties())
    await client.connect()
    await client.publish("jobs", "k", b"", AmqpProperties())
    assert len(connector.connections) == 2


async def test_closing_a_never_opened_client_marks_it_closed(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    await client.close()
    with pytest.raises(AmqpNotConnected):
        await client.get("q")
    assert connector.urls == []


async def test_a_connection_whose_channel_fails_is_closed_again(
    connector: FakeConnector,
) -> None:
    connector.channel_failure = amqp_exceptions.AMQPError("no channel")
    client = _client(connector)
    with pytest.raises(amqp_exceptions.AMQPError):
        await client.connect()
    assert connector.connections[0].closed
    connector.channel_failure = None
    await client.connect()
    assert len(connector.connections) == 2


async def test_a_deleted_queue_is_not_declared_again(connector: FakeConnector) -> None:
    client = _client(connector)
    await client.declare_queue("gone", exclusive=True)
    await client.delete_queue("gone")
    await client.delete_exchange("x")
    await client.bind("gone", "x", "k")
    channel = connector.connections[0].channels[0]
    assert channel.deleted == ["gone", "exchange:x"]
    # Forgotten, so a later bind asks the broker for it rather than reusing the old object.
    assert channel.fetched == [("gone", False)]


async def test_declares_and_binds_map_to_the_channel(connector: FakeConnector) -> None:
    client = _client(connector)
    await client.declare_exchange("vibey.jobs", "topic")
    name = await client.declare_queue("", arguments={"x-queue-type": "quorum"}, exclusive=True)
    await client.bind(name, "vibey.jobs", "job.p")
    await client.bind("elsewhere", "vibey.jobs", "job.q")
    channel = connector.connections[0].channels[0]
    assert channel.exchanges == [("vibey.jobs", "topic", True)]
    assert name == "amq.gen-x"
    assert channel.declared == [
        (
            "",
            {
                "durable": True,
                "exclusive": True,
                "auto_delete": False,
                "arguments": {"x-queue-type": "quorum"},
            },
        )
    ]
    # A queue declared here is bound through its own object, so a reconnect rebinds it.
    assert channel.fetched == [("elsewhere", False)]
    assert channel.queues[name].bound == [("vibey.jobs", "job.p")]
    assert channel.queues["elsewhere"].bound == [("vibey.jobs", "job.q")]


async def test_a_queue_declared_without_arguments_passes_none(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    await client.declare_queue("q")
    assert connector.connections[0].channels[0].declared[0][1]["arguments"] is None


async def test_an_unknown_exchange_kind_is_refused(connector: FakeConnector) -> None:
    with pytest.raises(ValueError, match="direct, topic or fanout"):
        await _client(connector).declare_exchange("x", "headers")


@pytest.mark.parametrize("what", ["exchange", "queue"])
async def test_a_redeclare_with_other_arguments_is_an_amqp_error(
    connector: FakeConnector, what: str
) -> None:
    client = _client(connector)
    await client.connect()
    connector.connections[0].channels[0].refuse = amqp_exceptions.ChannelPreconditionFailed(
        "PRECONDITION_FAILED"
    )
    with pytest.raises(AmqpError) as caught:
        if what == "exchange":
            await client.declare_exchange("x", "fanout")
        else:
            await client.declare_queue("x")
    assert (
        str(caught.value) == f"PRECONDITION_FAILED - {what} 'x' was declared with other arguments"
    )


async def test_publish_waits_for_the_confirm(connector: FakeConnector) -> None:
    client = _client(connector)
    properties = AmqpProperties(message_id="m1", type="test", headers={"h": "v"})
    await client.publish("jobs", "k", b"body", properties)
    exchange = connector.connections[0].channels[0].exchange
    message, routing_key, mandatory, timeout = exchange.sent[0]
    assert (routing_key, mandatory, timeout) == ("k", True, 10.0)
    assert message.body == b"body"
    assert message.content_type == "application/json"
    assert message.delivery_mode == 2
    assert (message.message_id, message.type, message.headers) == ("m1", "test", {"h": "v"})


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (amqp_exceptions.DeliveryError(None, commands.Basic.Nack(delivery_tag=1)), "DeliveryError"),
        (amqp_exceptions.ChannelInvalidStateError("gone"), "ChannelInvalidStateError"),
        (TimeoutError(), "TimeoutError"),
        (None, "no Basic.Ack"),
    ],
)
async def test_publish_raises_when_the_broker_does_not_confirm(
    connector: FakeConnector, answer: object, reason: str
) -> None:
    client = _client(connector)
    await client.connect()
    connector.connections[0].channels[0].exchange.answer = answer
    with pytest.raises(AmqpPublishError) as caught:
        await client.publish("jobs", "nowhere", b"", AmqpProperties())
    assert str(caught.value) == (
        f"publish to 'jobs' with routing key 'nowhere' was not confirmed: {reason}"
    )


async def test_consume_opens_a_channel_per_consumer_with_its_prefetch(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    inbox = Inbox()
    await client.consume("a", prefetch=4, handler=inbox)
    await client.consume("b", prefetch=1, handler=inbox)
    _, first, second = connector.connections[0].channels
    assert (first.keywords, first.prefetch) == ({"publisher_confirms": False}, 4)
    assert (second.keywords, second.prefetch) == ({"publisher_confirms": False}, 1)
    # ensure=True registers the queue with the channel, so a reconnect consumes again.
    assert first.fetched == [("a", True)]

    Heartbeat.reset_state()
    await first.queues["a"].callback(FakeIncomingMessage(body=b"one"))
    assert [type(d) for d in inbox.deliveries] == [AmqpDelivery]
    assert inbox.deliveries[0].body == b"one"
    assert Heartbeat.metrics_snapshot()["last_consumer_iteration_age_seconds"] is not None


async def test_a_prefetch_below_one_opens_no_channel(connector: FakeConnector) -> None:
    client = _client(connector)
    with pytest.raises(ValueError, match="at least 1"):
        await client.consume("a", prefetch=0, handler=Inbox())
    assert connector.urls == []


async def test_consuming_a_missing_queue_closes_the_channel_and_names_it(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    await client.connect()
    connector.connections[0].queues_are_missing = True
    with pytest.raises(AmqpError, match="NOT_FOUND - no queue 'gone'"):
        await client.consume("gone", prefetch=1, handler=Inbox())
    assert connector.connections[0].channels[-1].closed


async def test_cancel_stops_one_consumer(connector: FakeConnector) -> None:
    client = _client(connector)
    tag = await client.consume("a", prefetch=1, handler=Inbox())
    await client.cancel("nope")
    await client.cancel(tag)
    await client.cancel(tag)
    assert connector.connections[0].channels[1].queues["a"].cancelled == [tag]


async def test_get_maps_to_basic_get_without_auto_ack(connector: FakeConnector) -> None:
    client = _client(connector)
    assert await client.get("q") is None
    queue = connector.connections[0].channels[0].queues["q"]
    queue.waiting = FakeIncomingMessage(body=b"head")
    delivery = await client.get("q")
    assert delivery is not None and delivery.body == b"head"
    assert queue.got == [(False, False), (False, False)]


@pytest.mark.parametrize(
    ("settle", "call"),
    [
        ("complete", "ack"),
        # Not nack: RabbitMQ 4.3 does not count a nack toward the delivery limit.
        ("abandon", "reject requeue=True"),
        ("dead_letter", "reject requeue=False"),
    ],
)
async def test_settles_map_to_ack_nack_and_reject(settle: str, call: str) -> None:
    message = FakeIncomingMessage()
    delivery = AmqpDelivery(message)
    Heartbeat.reset_state()
    assert await getattr(delivery, settle)() is True
    assert await getattr(delivery, settle)() is False
    assert message.calls == [call]
    assert Heartbeat.metrics_snapshot()["last_sb_settle_age_seconds"] is not None


@pytest.mark.parametrize(
    "failure",
    [
        amqp_exceptions.ChannelInvalidStateError("closed"),
        amqp_exceptions.MessageProcessError("done", None),
    ],
)
async def test_a_settle_the_broker_can_no_longer_take_returns_false(failure: Exception) -> None:
    Heartbeat.reset_state()
    assert await AmqpDelivery(FakeIncomingMessage(failure=failure)).complete() is False
    assert Heartbeat.metrics_snapshot()["last_sb_settle_age_seconds"] is None


def test_the_delivery_reads_its_properties_and_count() -> None:
    delivery = AmqpDelivery(FakeIncomingMessage(headers={"x-delivery-count": 3}, redelivered=True))
    assert (delivery.delivery_count, delivery.redelivered, delivery.routing_key) == (3, True, "k")
    assert delivery.properties == AmqpProperties(
        message_id="m",
        correlation_id="c",
        reply_to="r",
        type="t",
        content_type="text/plain",
        delivery_mode=1,
        priority=3,
        headers={"x-delivery-count": 3},
    )


def test_an_incoming_message_with_nothing_set_gets_the_defaults() -> None:
    delivery = AmqpDelivery(
        FakeIncomingMessage(
            headers=None,
            content_type=None,
            delivery_mode=None,
            routing_key=None,
            redelivered=None,
        )
    )
    assert (delivery.delivery_count, delivery.routing_key, delivery.redelivered) == (0, "", False)
    assert delivery.properties.content_type == "application/json"
    assert delivery.properties.delivery_mode == 2
    assert delivery.properties.headers == {}


def test_the_client_and_its_delivery_satisfy_their_interfaces() -> None:
    assert isinstance(AmqpClient(AmqpSettings("amqp://x/")), AmqpClientInterface)
    assert isinstance(AmqpDelivery(FakeIncomingMessage()), AmqpDeliveryInterface)


async def test_consumer_count_uses_a_passive_declare_on_its_own_channel(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    assert await client.consumer_count("q") == 3
    publish, temporary = connector.connections[0].channels
    assert temporary.declared == [("q", {"passive": True})]
    assert temporary.closed
    assert publish.declared == []


async def test_consumer_count_of_a_missing_queue_is_none(connector: FakeConnector) -> None:
    client = _client(connector)
    await client.connect()
    connector.connections[0].queues_are_missing = True
    assert await client.consumer_count("gone") is None
    assert connector.connections[0].channels[-1].closed


async def test_consumer_count_closes_an_already_closed_channel_quietly(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    await client.connect()
    connector.connections[0].close_failure = amqp_exceptions.ChannelInvalidStateError("closed")
    assert await client.consumer_count("q") == 3


async def test_consumer_count_on_a_closed_client_refuses(connector: FakeConnector) -> None:
    client = _client(connector)
    await client.close()
    with pytest.raises(AmqpNotConnected):
        await client.consumer_count("q")


async def test_queue_depth_uses_a_passive_declare_on_its_own_channel(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    assert await client.queue_depth("q") == 7
    publish, temporary = connector.connections[0].channels
    assert temporary.declared == [("q", {"passive": True})]
    assert temporary.closed
    assert publish.declared == []


async def test_queue_depth_of_a_missing_queue_is_none(connector: FakeConnector) -> None:
    client = _client(connector)
    await client.connect()
    connector.connections[0].queues_are_missing = True
    assert await client.queue_depth("gone") is None
    assert connector.connections[0].channels[-1].closed


async def test_queue_depth_on_a_closed_client_refuses(connector: FakeConnector) -> None:
    client = _client(connector)
    await client.close()
    with pytest.raises(AmqpNotConnected):
        await client.queue_depth("q")


async def _unconsumed(client: AmqpClient, connector: FakeConnector) -> FakeConnection:
    """A connected client whose broker reports no consumer on any queue."""
    await client.connect()
    connection = connector.connections[0]
    connection.consumers = 0
    return connection


async def test_an_exclusive_consumer_takes_the_lock_before_it_fetches_the_queue(
    connector: FakeConnector,
) -> None:
    # The order matters after a reconnect: a refused lock must stop the consumer being restored.
    client = _client(connector)
    connection = await _unconsumed(client, connector)

    await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)

    channel = connection.channels[-1]
    assert channel.steps == ["lock q.lock", "fetch q"]
    assert channel.declared[0] == ("q.lock", {"exclusive": True})
    assert channel.queues["q"].callback is not None


async def test_a_plain_consumer_takes_no_lock(connector: FakeConnector) -> None:
    client = _client(connector)
    await client.consume("q", prefetch=1, handler=Inbox())

    assert connector.connections[0].channels[-1].declared == []


async def test_a_held_lock_refuses_the_consumer_and_names_the_queue(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    connection = await _unconsumed(client, connector)
    connection.locked = True

    with pytest.raises(AmqpExclusiveConsumerRefused) as raised:
        await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)

    assert raised.value.queue == "q"
    assert isinstance(raised.value.__cause__, ChannelLockedResource)
    assert connection.channels[-1].closed
    assert connection.channels[-1].fetched == []

    connection.locked = False  # the refusal left nothing behind in this client
    assert await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)


async def test_a_queue_that_has_a_consumer_refuses_an_exclusive_one(
    connector: FakeConnector,
) -> None:
    client = _client(connector)

    with pytest.raises(AmqpExclusiveConsumerRefused):
        await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)

    assert [c.declared for c in connector.connections[0].channels[1:]] == [
        [("q", {"passive": True})]
    ]


async def test_one_client_is_refused_the_second_exclusive_consumer(
    connector: FakeConnector,
) -> None:
    # The broker lets one connection declare its own exclusive queue again, so the client must not.
    client = _client(connector)
    await _unconsumed(client, connector)

    outcomes = await asyncio.gather(
        client.consume("q", prefetch=1, handler=Inbox(), exclusive=True),
        client.consume("q", prefetch=1, handler=Inbox(), exclusive=True),
        return_exceptions=True,
    )

    assert [type(o) for o in outcomes] == [str, AmqpExclusiveConsumerRefused]


async def test_consuming_a_missing_queue_exclusively_takes_no_lock(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    connection = await _unconsumed(client, connector)
    connection.queues_are_missing = True

    with pytest.raises(AmqpError, match="NOT_FOUND"):
        await client.consume("gone", prefetch=1, handler=Inbox(), exclusive=True)

    assert all("lock gone.lock" not in c.steps for c in connection.channels)


async def test_a_consume_that_fails_after_the_lock_gives_the_lock_back(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    connection = await _unconsumed(client, connector)
    connection.vanished = True  # deleted between the look and the fetch

    with pytest.raises(AmqpError, match="NOT_FOUND"):
        await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)

    assert connection.channels[-1].closed
    assert connection.channels[0].deleted == ["q.lock"]  # on the publish channel
    connection.vanished = False
    assert await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)


async def test_cancelling_an_exclusive_consumer_releases_its_lock(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    connection = await _unconsumed(client, connector)
    tag = await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)
    channel = connection.channels[-1]

    await client.cancel(tag)

    assert channel.queues["q"].cancelled == [tag]
    assert channel.deleted == ["q.lock"]
    assert await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)


async def test_a_lock_the_consumer_channel_cannot_delete_is_still_released(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    connection = await _unconsumed(client, connector)
    tag = await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)
    channel = connection.channels[-1]
    channel.delete_failure = amqp_exceptions.ChannelInvalidStateError("gone")

    await client.cancel(tag)

    assert channel.closed  # so a reconnect cannot declare the lock again with no consumer
    assert connection.channels[0].deleted == ["q.lock"]  # on the publish channel
    assert await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)


async def test_a_consumer_that_cannot_be_cancelled_still_releases_its_lock(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    connection = await _unconsumed(client, connector)
    tag = await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)
    channel = connection.channels[-1]
    channel.queues["q"].cancel_failure = amqp_exceptions.ChannelInvalidStateError("gone")

    with pytest.raises(amqp_exceptions.ChannelInvalidStateError):
        await client.cancel(tag)

    assert channel.closed  # which ends the consumer the cancel could not
    assert connection.channels[0].deleted == ["q.lock"]
    assert await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)


async def test_cancelling_a_plain_consumer_deletes_no_queue(connector: FakeConnector) -> None:
    client = _client(connector)
    tag = await client.consume("q", prefetch=1, handler=Inbox())

    await client.cancel(tag)

    assert connector.connections[0].channels[-1].deleted == []


async def test_closing_the_client_forgets_its_locks(connector: FakeConnector) -> None:
    client = _client(connector)
    await _unconsumed(client, connector)
    await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)
    await client.close()

    await client.connect()
    connector.connections[1].consumers = 0
    assert await client.consume("q", prefetch=1, handler=Inbox(), exclusive=True)


async def test_unconfirmed_publish_uses_one_extra_channel_without_confirms(
    connector: FakeConnector,
) -> None:
    client = _client(connector)

    await asyncio.gather(
        client.publish("x", "a", b"1", AmqpProperties(), mandatory=False, confirm=False),
        client.publish("x", "b", b"2", AmqpProperties(), mandatory=False, confirm=False),
    )
    await client.publish("x", "c", b"3", AmqpProperties(), mandatory=False, confirm=False)

    main, extra = connector.connections[0].channels
    assert extra.keywords == {"publisher_confirms": False}
    assert [(key, mandatory) for _, key, mandatory, _ in extra.exchange.sent] == [
        ("a", False),
        ("b", False),
        ("c", False),
    ]
    assert main.exchange.sent == []


async def test_an_unconfirmed_publish_does_not_look_for_an_ack(connector: FakeConnector) -> None:
    client = _client(connector)
    await client.publish("x", "a", b"1", AmqpProperties(), mandatory=False, confirm=False)
    extra = connector.connections[0].channels[1]
    extra.exchange.answer = None  # what aio-pika returns without publisher confirms

    await client.publish("x", "b", b"2", AmqpProperties(), mandatory=False, confirm=False)

    assert len(extra.exchange.sent) == 2


async def test_an_unconfirmed_publish_that_cannot_be_sent_is_a_publish_error(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    await client.publish("x", "a", b"1", AmqpProperties(), mandatory=False, confirm=False)
    extra = connector.connections[0].channels[1]
    extra.exchange.answer = amqp_exceptions.ChannelInvalidStateError("closed")

    with pytest.raises(AmqpPublishError, match="was not sent: ChannelInvalidStateError"):
        await client.publish("x", "b", b"2", AmqpProperties(), mandatory=False, confirm=False)


@pytest.mark.parametrize("confirm", [True, False])
async def test_default_exchange_publish_uses_the_channel_default_exchange(
    connector: FakeConnector, confirm: bool
) -> None:
    client = _client(connector)

    await client.publish("", "q", b"1", AmqpProperties(), mandatory=confirm, confirm=confirm)

    used = connector.connections[0].channels[0 if confirm else 1]
    assert [key for _, key, _, _ in used.default_exchange.sent] == ["q"]
    assert used.exchange.sent == []


async def test_unconfirmed_mandatory_publish_is_refused_before_connecting(
    connector: FakeConnector,
) -> None:
    client = _client(connector)

    with pytest.raises(ValueError, match="an unconfirmed publish cannot be mandatory"):
        await client.publish("x", "k", b"1", AmqpProperties(), confirm=False)

    assert connector.urls == []


@pytest.mark.parametrize("failure", [None, RuntimeError("already closed")])
async def test_close_closes_the_unconfirmed_channel(
    connector: FakeConnector, failure: Exception | None
) -> None:
    client = _client(connector)
    await client.publish("x", "a", b"1", AmqpProperties(), mandatory=False, confirm=False)
    connection = connector.connections[0]
    connection.channels[1].close_failure = failure

    await client.close()

    assert connection.channels[1].closed and connection.closed
    await client.connect()
    await client.publish("x", "b", b"2", AmqpProperties(), mandatory=False, confirm=False)
    assert len(connector.connections[1].channels) == 2  # opened afresh, not reused


async def test_a_close_that_overtakes_the_first_unconfirmed_publish_is_reported(
    connector: FakeConnector,
) -> None:
    client = _client(connector)

    _, published, _ = await asyncio.gather(
        client.connect(),
        client.publish("x", "a", b"1", AmqpProperties(), mandatory=False, confirm=False),
        client.close(),
        return_exceptions=True,
    )

    assert isinstance(published, AmqpNotConnected)
    assert len(connector.connections[0].channels) == 1


@pytest.mark.parametrize("kind", [{"exclusive": True}, {"auto_delete": True}, {"durable": False}])
async def test_a_consumer_declares_a_queue_that_does_not_outlive_a_connection(
    connector: FakeConnector, kind: dict[str, bool]
) -> None:
    client = _client(connector)
    await client.declare_queue("q", arguments={"x-max-length": 1}, **kind)

    await client.consume("q", prefetch=1, handler=Inbox())

    declaring, consuming = connector.connections[0].channels
    assert consuming.declared == declaring.declared
    assert consuming.fetched == []


async def test_a_consumer_only_looks_for_a_queue_that_outlives_a_connection(
    connector: FakeConnector,
) -> None:
    client = _client(connector)
    await client.declare_queue("q")

    await client.consume("q", prefetch=1, handler=Inbox())

    consuming = connector.connections[0].channels[1]
    assert consuming.declared == [] and consuming.fetched == [("q", True)]
