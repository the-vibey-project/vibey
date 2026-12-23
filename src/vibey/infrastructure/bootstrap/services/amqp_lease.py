# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A lease held by owning an exclusive queue on a connection of its own."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable

from aio_pika.abc import AbstractConnection

from vibey.infrastructure.bootstrap.services.interfaces.amqp_lease_interface import (
    AmqpLeaseInterface,
)


class AmqpLease(AmqpLeaseInterface):
    """Held while its connection lives. Nothing reconnects it, so a closed connection that
    ``release`` did not cause is the loss."""

    def __init__(
        self, name: str, connection: AbstractConnection, forget: Callable[[AmqpLease], None]
    ) -> None:
        self._name = name
        self._connection = connection
        self._forget = forget
        self._released = False
        self._lost = asyncio.Event()
        connection.close_callbacks.add(self._on_close)
        if connection.is_closed:  # gone before anything could watch it
            self._lost.set()

    @property
    def name(self) -> str:
        return self._name

    def is_lost(self) -> bool:
        return self._lost.is_set()

    async def wait_lost(self) -> None:
        await self._lost.wait()

    async def release(self) -> None:
        if self._released:
            return
        self._released = True
        self._forget(self)
        # Already closed, or closing badly: either way the broker drops the queue with it.
        with contextlib.suppress(Exception):
            await self._connection.close()

    def _on_close(self, sender: object, exc: BaseException | None) -> None:
        if not self._released:
            self._lost.set()
