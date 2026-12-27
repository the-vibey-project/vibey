# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.bus_inspector_port_interface import (
    BusInspectorPortInterface,
)
from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface


@runtime_checkable
class InMemoryBusInterface(BusPortInterface, BusInspectorPortInterface, Protocol):
    """The in-memory implementation of the Bus port, and of the reaper's view of it."""

    async def reject(self, queue: str, *, reason: str = ...) -> bool:
        """Dead-letter the head of `queue`, as `basic.reject(requeue=false)` does."""
        ...

    def policy(self, name: str) -> dict[str, object] | None:
        """The policy document kept under `name`."""
        ...
