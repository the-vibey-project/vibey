# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Exclusive leases from the broker: one owner per name (ADR-0047 §1)."""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable

import aio_pika
from aio_pika.abc import AbstractConnection
from aiormq.exceptions import ChannelLockedResource

from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_lease import AmqpLease
from vibey.infrastructure.bootstrap.services.interfaces.amqp_leases_interface import (
    AmqpLeasesInterface,
)


class AmqpLeases(AmqpLeasesInterface):
    """Each lease has its own plain (non-robust) connection.

    A robust connection declares its queues again when it reconnects, so a lease on one could
    be taken back silently after a network blip: a second instance, however briefly. The
    default connector therefore never reconnects, and a closed connection is the loss."""

    def __init__(
        self,
        settings: AmqpSettings,
        *,
        connector: Callable[[str], Awaitable[AbstractConnection]] = aio_pika.connect,
    ) -> None:
        self._settings = settings
        self.connector = connector
        self._held: set[AmqpLease] = set()

    async def acquire_exclusive(self, name: str) -> AmqpLease | None:
        if not name:
            raise ValueError("a lease needs a name")
        url = self._settings.to_connection_url(f"{self._settings.connection_name}.lease.{name}")
        try:
            connection = await self.connector(url)
            try:
                channel = await connection.channel()
                await channel.declare_queue(name, exclusive=True, auto_delete=True, durable=False)
            except BaseException:
                with contextlib.suppress(Exception):
                    await connection.close()
                raise
        except ChannelLockedResource:
            return None
        except Exception as exc:
            # The type only: a connection error's text can hold the URL, password and all.
            raise AmqpError(f"could not take the lease {name!r}: {type(exc).__name__}") from exc
        lease = AmqpLease(name, connection, self._held.discard)
        self._held.add(lease)
        return lease

    async def close(self) -> None:
        for lease in list(self._held):
            await lease.release()
