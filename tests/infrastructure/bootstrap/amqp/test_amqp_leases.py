# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`AmqpLeases` against a fake aio-pika connection: no broker."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from urllib.parse import parse_qsl, urlsplit

import aio_pika
import pytest
from aiormq.exceptions import ChannelLockedResource

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_leases import AmqpLeases
from vibey.infrastructure.bootstrap.services.interfaces.amqp_lease_interface import (
    AmqpLeaseInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_leases_interface import (
    AmqpLeasesInterface,
)


class FakeCallbacks:
    def __init__(self) -> None:
        self.added: list[Callable[..., None]] = []

    def add(self, callback: Callable[..., None]) -> None:
        self.added.append(callback)


class FakeChannel:
    def __init__(self, failure: BaseException | None) -> None:
        self.failure = failure
        self.declared: list[tuple[str, dict[str, object]]] = []

    async def declare_queue(self, name: str, **keywords: object) -> None:
        if self.failure is not None:
            raise self.failure
        self.declared.append((name, keywords))


class FakeConnection:
    def __init__(self, failure: BaseException | None) -> None:
        self.close_callbacks = FakeCallbacks()
        self.opened = FakeChannel(failure)
        self.is_closed = False
        self.closes = 0
        self.close_failure: Exception | None = None

    async def channel(self) -> FakeChannel:
        return self.opened

    async def close(self) -> None:
        self.closes += 1
        self.is_closed = True
        if self.close_failure is not None:
            raise self.close_failure

    def drop(self) -> None:
        """What aio-pika does when the connection goes, for whatever reason."""
        self.is_closed = True
        for callback in self.close_callbacks.added:
            callback(self, ConnectionError("gone"))


class FakeConnector:
    def __init__(self) -> None:
        self.urls: list[str] = []
        self.connections: list[FakeConnection] = []
        self.refusal: Exception | None = None  # the connect itself fails
        self.declare_failure: BaseException | None = None
        self.close_failure: Exception | None = None
        self.already_closed = False

    async def __call__(self, url: str) -> FakeConnection:
        self.urls.append(url)
        if self.refusal is not None:
            raise self.refusal
        connection = FakeConnection(self.declare_failure)
        connection.close_failure = self.close_failure
        connection.is_closed = self.already_closed
        self.connections.append(connection)
        return connection


def _leases(connector: FakeConnector) -> AmqpLeases:
    settings = AmqpSettings("amqp://vibey:s3cret@broker/%2F", heartbeat_seconds=7)
    return AmqpLeases(settings, connector=connector)


def test_the_default_connector_never_reconnects() -> None:
    leases = AmqpLeases(AmqpSettings("amqp://broker/"))

    assert leases.connector is aio_pika.connect
    assert leases.connector is not aio_pika.connect_robust


async def test_acquire_declares_an_exclusive_auto_delete_queue_on_its_own_connection() -> None:
    connector = FakeConnector()
    leases = _leases(connector)

    lease = await leases.acquire_exclusive("v.surface.cache.lock")
    await leases.acquire_exclusive("v.surface.mail.lock")

    assert isinstance(leases, AmqpLeasesInterface) and isinstance(lease, AmqpLeaseInterface)
    assert lease.name == "v.surface.cache.lock" and not lease.is_lost()
    assert len(connector.connections) == 2
    assert connector.connections[0].opened.declared == [
        ("v.surface.cache.lock", {"exclusive": True, "auto_delete": True, "durable": False})
    ]
    assert dict(parse_qsl(urlsplit(connector.urls[0]).query)) == {
        "name": "vibey.lease.v.surface.cache.lock",
        "heartbeat": "7",
    }


async def test_a_locked_name_returns_none_and_closes_the_connection() -> None:
    connector = FakeConnector()
    connector.declare_failure = ChannelLockedResource("RESOURCE_LOCKED")

    assert await _leases(connector).acquire_exclusive("x") is None

    assert connector.connections[0].closes == 1


async def test_another_declare_error_is_an_amqp_error_naming_the_lease() -> None:
    connector = FakeConnector()
    connector.declare_failure = RuntimeError("amqp://vibey:s3cret@broker")
    connector.close_failure = RuntimeError("already closing")

    with pytest.raises(AmqpError) as refused:
        await _leases(connector).acquire_exclusive("x")

    assert str(refused.value) == "could not take the lease 'x': RuntimeError"
    assert refused.value.__cause__ is connector.declare_failure
    assert connector.connections[0].closes == 1


async def test_a_broker_that_cannot_be_reached_is_an_amqp_error() -> None:
    connector = FakeConnector()
    connector.refusal = ConnectionError("refused")

    with pytest.raises(AmqpError, match="could not take the lease 'x': ConnectionError"):
        await _leases(connector).acquire_exclusive("x")


async def test_a_cancelled_acquire_closes_its_connection() -> None:
    connector = FakeConnector()
    connector.declare_failure = asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await _leases(connector).acquire_exclusive("x")

    assert connector.connections[0].closes == 1


async def test_a_closed_connection_marks_the_lease_lost() -> None:
    connector = FakeConnector()
    lease = await _leases(connector).acquire_exclusive("x")
    assert lease is not None
    waiter = asyncio.create_task(lease.wait_lost())
    await asyncio.sleep(0)
    assert not waiter.done()

    connector.connections[0].drop()
    await waiter

    assert lease.is_lost()
    await lease.release()  # releasing what was lost is allowed, and it stays lost
    assert lease.is_lost()


async def test_a_connection_gone_before_it_could_be_watched_is_a_lost_lease() -> None:
    connector = FakeConnector()
    connector.already_closed = True

    lease = await _leases(connector).acquire_exclusive("x")

    assert lease is not None and lease.is_lost()


async def test_release_is_idempotent_and_is_not_a_loss() -> None:
    connector = FakeConnector()
    lease = await _leases(connector).acquire_exclusive("x")
    assert lease is not None
    connection = connector.connections[0]

    await lease.release()
    await lease.release()
    connection.drop()  # the close this release caused

    assert connection.closes == 1 and not lease.is_lost()


async def test_close_releases_every_held_lease() -> None:
    connector = FakeConnector()
    connector.close_failure = RuntimeError("already closed")
    leases = _leases(connector)
    first = await leases.acquire_exclusive("x")
    await leases.acquire_exclusive("y")
    await leases.acquire_exclusive("z")
    assert first is not None
    await first.release()

    await leases.close()
    await leases.close()

    assert [connection.closes for connection in connector.connections] == [1, 1, 1]


async def test_an_empty_name_is_refused() -> None:
    connector = FakeConnector()

    with pytest.raises(ValueError, match="a lease needs a name"):
        await _leases(connector).acquire_exclusive("")

    assert connector.urls == []
