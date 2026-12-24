# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`AmqpClient` against a real RabbitMQ; skipped, saying so, without one.

Set `VIBEY_TEST_AMQP_URL` (for example `amqp://guest:guest@localhost:5672/%2F`). Every queue
here expires on its own, and the reconnect test cuts only this module's own proxy, never a
connection that another program holds.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
from collections.abc import AsyncIterator
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import pytest

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_exclusive_consumer_refused import (
    AmqpExclusiveConsumerRefused,
)
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.models.amqp_publish_error import AmqpPublishError
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.amqp_leases import AmqpLeases
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)

URL = os.environ.get("VIBEY_TEST_AMQP_URL", "")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not URL, reason="set VIBEY_TEST_AMQP_URL to run against a real RabbitMQ"),
]

EXPIRES = {"x-expires": 600000}


class Proxy:
    """A TCP relay to the broker whose connections the test can cut."""

    def __init__(self, url: str) -> None:
        self._parts = urlsplit(url)
        self._writers: list[asyncio.StreamWriter] = []
        self.url = ""
        self.accepted = 0

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._relay, "127.0.0.1", 0)
        port = self._server.sockets[0].getsockname()[1]
        userinfo, at, _ = self._parts.netloc.rpartition("@")
        netloc = f"{userinfo}{at}127.0.0.1:{port}"
        self.url = urlunsplit(self._parts._replace(netloc=netloc))

    async def _relay(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        up_reader, up_writer = await asyncio.open_connection(
            self._parts.hostname, self._parts.port or 5672
        )
        self._writers += [writer, up_writer]
        self.accepted += 1
        await asyncio.gather(self._pipe(reader, up_writer), self._pipe(up_reader, writer))

    async def _pipe(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while data := await reader.read(65536):
                writer.write(data)
                await writer.drain()
        except OSError:
            pass  # the other side was cut
        finally:
            writer.close()

    def cut(self) -> None:
        for writer in self._writers:
            writer.transport.abort()
        self._writers.clear()

    async def stop(self) -> None:
        self._server.close()
        self.cut()


@pytest.fixture
async def client() -> AsyncIterator[AmqpClient]:
    client = AmqpClient(AmqpSettings(URL, connection_name="vibey-test"))
    yield client
    await client.close()


async def _get(client: AmqpClient, queue: str, seconds: float = 5) -> AmqpDeliveryInterface | None:
    for _ in range(int(seconds / 0.05)):
        if delivery := await client.get(queue):
            return delivery
        await asyncio.sleep(0.05)
    return None


async def test_round_trip_against_a_real_broker(client: AmqpClient) -> None:
    suffix = uuid4().hex[:8]
    await client.declare_exchange("vibey.test.amqp", "topic")
    queue = await client.declare_queue("", exclusive=True, auto_delete=True)
    await client.bind(queue, "vibey.test.amqp", f"t.{suffix}")
    properties = AmqpProperties(message_id="m1", type="test")
    await client.publish("vibey.test.amqp", f"t.{suffix}", b'{"n": 1}', properties)

    delivery = await _get(client, queue)

    assert delivery is not None
    assert (delivery.body, delivery.properties.message_id) == (b'{"n": 1}', "m1")
    assert (delivery.routing_key, delivery.delivery_count) == (f"t.{suffix}", 0)
    assert await delivery.complete() is True
    assert await delivery.complete() is False
    with pytest.raises(AmqpPublishError):
        await client.publish("vibey.test.amqp", f"none.{suffix}", b"", AmqpProperties())


async def test_the_client_survives_the_brokers_refusals(client: AmqpClient) -> None:
    name = f"vibey.test.refusals.{uuid4().hex[:8]}"
    await client.declare_queue(name, arguments=EXPIRES)
    with pytest.raises(AmqpError, match="PRECONDITION_FAILED"):
        await client.declare_queue(name, arguments={"x-expires": 700000})
    with pytest.raises(AmqpError, match="NOT_FOUND"):
        await client.consume(f"{name}.missing", prefetch=1, handler=_ignore)
    assert await client.declare_queue(name, arguments=EXPIRES) == name


async def _ignore(delivery: AmqpDeliveryInterface) -> None:
    await delivery.complete()


async def test_quorum_delivery_limit_dead_letters_after_channel_closes(
    client: AmqpClient,
) -> None:
    suffix = uuid4().hex[:8]
    dead, work = f"vibey.test.dead.{suffix}", f"vibey.test.work.{suffix}"
    await client.declare_exchange("vibey.test.amqp", "topic")
    await client.declare_exchange("vibey.test.amqp.dlx", "fanout")
    await client.declare_queue(dead, arguments=EXPIRES)
    await client.bind(dead, "vibey.test.amqp.dlx", "")
    await client.declare_queue(
        work,
        arguments={
            "x-queue-type": "quorum",
            "x-delivery-limit": 1,
            "x-dead-letter-exchange": "vibey.test.amqp.dlx",
            **EXPIRES,
        },
    )
    await client.bind(work, "vibey.test.amqp", f"w.{suffix}")
    await client.publish("vibey.test.amqp", f"w.{suffix}", b"poison", AmqpProperties())

    found = None
    for _ in range(3):
        worker = AmqpClient(AmqpSettings(URL))
        arrived = asyncio.Event()

        async def hold(delivery: AmqpDeliveryInterface, seen: asyncio.Event = arrived) -> None:
            seen.set()

        await worker.consume(work, prefetch=1, handler=hold)
        try:
            await asyncio.wait_for(arrived.wait(), 10)
        except TimeoutError:
            pass  # already buried
        await worker.close()
        if found := await _get(client, dead, 2):
            break

    assert found is not None and found.body == b"poison"


async def test_a_consumer_is_consuming_again_after_the_connection_drops() -> None:
    proxy = Proxy(URL)
    await proxy.start()
    client = AmqpClient(AmqpSettings(proxy.url, connection_name="vibey-test-reconnect"))
    direct = AmqpClient(AmqpSettings(URL))
    queue = f"vibey.test.reconnect.{uuid4().hex[:8]}"
    bodies: asyncio.Queue[bytes] = asyncio.Queue()

    async def keep(delivery: AmqpDeliveryInterface) -> None:
        await delivery.complete()
        bodies.put_nowait(delivery.body)

    try:
        await client.declare_exchange("vibey.test.amqp", "topic")
        await client.declare_queue(queue, arguments=EXPIRES)
        await client.bind(queue, "vibey.test.amqp", queue)
        await client.consume(queue, prefetch=1, handler=keep)
        await direct.publish("vibey.test.amqp", queue, b"before", AmqpProperties())
        assert await asyncio.wait_for(bodies.get(), 10) == b"before"

        proxy.cut()
        await direct.publish("vibey.test.amqp", queue, b"after", AmqpProperties())

        # An ack cut in flight makes the broker send "before" again: at-least-once.
        async with asyncio.timeout(30):
            while await bodies.get() != b"after":
                pass
    finally:
        await client.close()
        await direct.close()
        await proxy.stop()


async def test_consumer_count_against_a_real_broker(client: AmqpClient) -> None:
    name = f"vibey.test.count.{uuid4().hex[:8]}"
    assert await client.consumer_count(name) is None
    await client.declare_queue(name, arguments=EXPIRES)
    assert await client.consumer_count(name) == 0
    tag = await client.consume(name, prefetch=1, handler=_ignore)
    assert await client.consumer_count(name) == 1
    await client.cancel(tag)
    assert await client.consumer_count(name) == 0


async def test_a_reply_goes_through_the_default_exchange(client: AmqpClient) -> None:
    queue = await client.declare_queue("", exclusive=True, auto_delete=True)
    await client.publish("", queue, b"reply", AmqpProperties())
    delivery = await _get(client, queue)
    assert delivery is not None and delivery.body == b"reply"
    assert await delivery.complete() is True


async def _depth_becomes(client: AmqpClient, queue: str, expected: int) -> int | None:
    """What the broker reports once it reaches `expected`, or what it still says after 5s."""
    depth = None
    for _ in range(100):
        if (depth := await client.queue_depth(queue)) == expected:
            break
        await asyncio.sleep(0.05)
    return depth


async def test_queue_depth_against_a_real_broker(client: AmqpClient) -> None:
    suffix = uuid4().hex[:8]
    queue, key = f"vibey.test.depth.{suffix}", f"d.{suffix}"
    assert await client.queue_depth(f"vibey.test.absent.{suffix}") is None
    await client.declare_exchange("vibey.test.amqp.depth", "direct")
    await client.declare_queue(queue, arguments={"x-queue-type": "quorum", **EXPIRES})
    await client.bind(queue, "vibey.test.amqp.depth", key)
    for body in (b"1", b"2", b"3"):
        await client.publish("vibey.test.amqp.depth", key, body, AmqpProperties())
    assert await _depth_becomes(client, queue, 3) == 3
    delivery = await client.get(queue)
    assert delivery is not None
    assert await _depth_becomes(client, queue, 2) == 2
    await delivery.abandon()
    assert await _depth_becomes(client, queue, 3) == 3


async def _exclusive(client: AmqpClient, queue: str, inbox: asyncio.Queue[bytes]) -> str:
    """Consume `queue` exclusively, waiting out the moment the broker takes to free it."""

    async def keep(delivery: AmqpDeliveryInterface) -> None:
        await delivery.complete()
        inbox.put_nowait(delivery.body)

    async with asyncio.timeout(10):
        while True:
            try:
                return await client.consume(queue, prefetch=1, handler=keep, exclusive=True)
            except AmqpExclusiveConsumerRefused:
                await asyncio.sleep(0.05)


async def test_a_quorum_queue_has_one_exclusive_consumer(client: AmqpClient) -> None:
    queue = f"vibey.test.exclusive.{uuid4().hex[:8]}"
    await client.declare_queue(queue, arguments={"x-queue-type": "quorum", **EXPIRES})
    other = AmqpClient(AmqpSettings(URL))
    try:
        tag = await client.consume(queue, prefetch=1, handler=_ignore, exclusive=True)
        for refused in (other, client):
            with pytest.raises(AmqpExclusiveConsumerRefused):
                await refused.consume(queue, prefetch=1, handler=_ignore, exclusive=True)
        await client.cancel(tag)

        await _exclusive(other, queue, asyncio.Queue())
    finally:
        await other.close()


async def test_a_plain_consumer_on_a_quorum_queue_refuses_an_exclusive_one(
    client: AmqpClient,
) -> None:
    queue = f"vibey.test.beside.{uuid4().hex[:8]}"
    await client.declare_queue(queue, arguments={"x-queue-type": "quorum", **EXPIRES})
    await client.consume(queue, prefetch=1, handler=_ignore)
    other = AmqpClient(AmqpSettings(URL))
    try:
        with pytest.raises(AmqpExclusiveConsumerRefused):
            await other.consume(queue, prefetch=1, handler=_ignore, exclusive=True)
    finally:
        await other.close()


async def test_a_consumer_that_lost_its_lock_consumes_nothing_until_it_is_free() -> None:
    proxy = Proxy(URL)
    await proxy.start()
    first = AmqpClient(AmqpSettings(proxy.url, connection_name="vibey-test-lock"))
    second = AmqpClient(AmqpSettings(URL))
    direct = AmqpClient(AmqpSettings(URL))
    queue = f"vibey.test.lost.{uuid4().hex[:8]}"
    mine: asyncio.Queue[bytes] = asyncio.Queue()
    held: list[bytes] = []

    async def hold(delivery: AmqpDeliveryInterface) -> None:
        held.append(delivery.body)  # never settled, so the rest stay ready in the queue

    try:
        await direct.declare_queue(queue, arguments={"x-queue-type": "quorum", **EXPIRES})
        await _exclusive(first, queue, mine)
        connections = proxy.accepted

        proxy.cut()
        async with asyncio.timeout(10):  # the second takes over before the first is back
            while await direct.consumer_count(queue):
                await asyncio.sleep(0.05)
        await second.consume(queue, prefetch=1, handler=hold, exclusive=True)
        for body in (b"1", b"2", b"3"):
            await direct.publish("", queue, body, AmqpProperties())

        async with asyncio.timeout(30):  # the first has tried again, been refused, and retried
            while proxy.accepted < connections + 2:
                await asyncio.sleep(0.05)
        assert mine.empty()  # not one of the waiting messages reached it, even for a moment
        assert held == [b"1"]

        await second.close()
        got = [await asyncio.wait_for(mine.get(), 30) for _ in range(3)]
        assert sorted(got) == [b"1", b"2", b"3"]
    finally:
        await first.close()
        await second.close()
        await direct.close()
        await proxy.stop()


async def test_the_default_exchange_reaches_a_queue_by_name() -> None:
    client = AmqpClient(AmqpSettings(URL))
    try:
        queue = await client.declare_queue("", durable=False, exclusive=True)
        await client.publish("", queue, b"confirmed", AmqpProperties())
        await client.publish("", queue, b"sent", AmqpProperties(), mandatory=False, confirm=False)
        for _ in range(200):
            if await client.queue_depth(queue) == 2:
                break
            await asyncio.sleep(0.01)
        assert await client.queue_depth(queue) == 2
    finally:
        await client.close()


async def test_an_unconfirmed_publish_recovers_after_the_broker_closes_its_channel() -> None:
    client = AmqpClient(AmqpSettings(URL))
    try:
        queue = await client.declare_queue("", durable=False, exclusive=True)
        # No such exchange: the broker answers by closing the channel, and nothing raises here.
        await client.publish(
            f"gone-{uuid4().hex}", "k", b"lost", AmqpProperties(), mandatory=False, confirm=False
        )
        for _ in range(200):
            await asyncio.sleep(0.05)
            try:
                await client.publish(
                    "", queue, b"after", AmqpProperties(), mandatory=False, confirm=False
                )
            except AmqpPublishError:
                continue
            await asyncio.sleep(0.05)
            if await client.queue_depth(queue):
                break
        assert await client.queue_depth(queue)
    finally:
        await client.close()


async def test_a_second_holder_is_refused_until_the_first_releases() -> None:
    name = f"vibey-test.{uuid4().hex}.lock"
    first, second = AmqpLeases(AmqpSettings(URL)), AmqpLeases(AmqpSettings(URL))
    try:
        held = await first.acquire_exclusive(name)
        assert held is not None
        assert await second.acquire_exclusive(name) is None
        await held.release()
        assert await second.acquire_exclusive(name) is not None
        assert not held.is_lost()
    finally:
        await first.close()
        await second.close()


async def test_a_cut_connection_loses_the_lease_and_nothing_takes_it_back() -> None:
    name = f"vibey-test.{uuid4().hex}.lock"
    proxy = Proxy(URL)
    await proxy.start()
    holder, other = AmqpLeases(AmqpSettings(proxy.url)), AmqpLeases(AmqpSettings(URL))
    try:
        held = await holder.acquire_exclusive(name)
        assert held is not None

        proxy.cut()
        await asyncio.wait_for(held.wait_lost(), timeout=10)

        successor = None
        for _ in range(100):
            if (successor := await other.acquire_exclusive(name)) is not None:
                break
            await asyncio.sleep(0.05)
        assert successor is not None and held.is_lost()
        assert proxy.accepted == 1  # the holder never reconnected
    finally:
        await holder.close()
        await other.close()
        await proxy.stop()


async def test_a_consumer_of_an_exclusive_queue_survives_a_reconnect() -> None:
    """The queue goes with the connection, so the reconnect has to declare it again before
    the consumer asks for it. aio-pika restores channels in no fixed order, so several
    consumers make it all but certain that one is restored ahead of the publish channel."""
    proxy = Proxy(URL)
    await proxy.start()
    client, other = AmqpClient(AmqpSettings(proxy.url)), AmqpClient(AmqpSettings(URL))
    got: list[bytes] = []

    async def handler(delivery: AmqpDeliveryInterface) -> None:
        got.append(delivery.body)
        await delivery.complete()

    try:
        names = []
        for _ in range(8):
            name = await client.declare_queue("", exclusive=True, auto_delete=True, durable=False)
            await client.consume(name, prefetch=4, handler=handler)
            names.append(name)

        proxy.cut()
        for _ in range(400):
            await asyncio.sleep(0.05)
            if proxy.accepted < 2:
                continue
            for name in names:
                if name.encode() not in got:
                    with contextlib.suppress(AmqpPublishError):
                        await other.publish("", name, name.encode(), AmqpProperties())
            if set(got) == {name.encode() for name in names}:
                break

        assert set(got) == {name.encode() for name in names}
    finally:
        await asyncio.wait_for(client.close(), timeout=5)
        await other.close()
        await proxy.stop()


async def test_abandoning_reaches_the_delivery_limit(client: AmqpClient) -> None:
    """RabbitMQ 4.3 counts a rejected requeue toward the limit, and not a nacked one."""
    name = f"vibey-test-limit-{uuid4().hex[:8]}"
    await client.declare_exchange(f"{name}.dlx", "fanout")
    await client.declare_queue(f"{name}.dead", arguments={"x-queue-type": "quorum"})
    await client.bind(f"{name}.dead", f"{name}.dlx", "")
    await client.declare_queue(
        name,
        arguments={
            "x-queue-type": "quorum",
            "x-delivery-limit": 2,
            "x-dead-letter-exchange": f"{name}.dlx",
        },
    )
    await client.publish("", name, b"x", AmqpProperties())

    handed_out = 0
    while handed_out < 6 and (delivery := await _get(client, name, seconds=1)):
        handed_out += 1
        await delivery.abandon()

    assert handed_out == 3
    buried = await _get(client, f"{name}.dead")
    assert buried is not None
    await buried.complete()
