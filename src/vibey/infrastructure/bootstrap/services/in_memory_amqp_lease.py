# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A lease from the in-memory broker."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from vibey.infrastructure.bootstrap.services.interfaces.in_memory_amqp_lease_interface import (
    InMemoryAmqpLeaseInterface,
)


class InMemoryAmqpLease(InMemoryAmqpLeaseInterface):
    """Held until released or lost; either way the owner is told to forget it."""

    def __init__(self, name: str, forget: Callable[[InMemoryAmqpLease], None]) -> None:
        self._name = name
        self._forget = forget
        self._released = False
        self._lost = asyncio.Event()

    @property
    def name(self) -> str:
        return self._name

    def is_lost(self) -> bool:
        return self._lost.is_set()

    async def wait_lost(self) -> None:
        await self._lost.wait()

    async def release(self) -> None:
        self._released = True
        self._forget(self)

    def simulate_loss(self) -> None:
        if self._released:
            return
        self._lost.set()
        self._forget(self)
