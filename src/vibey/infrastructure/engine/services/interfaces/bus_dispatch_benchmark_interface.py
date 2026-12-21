# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.bus_port_interface import BusPortInterface


@runtime_checkable
class BusDispatchBenchmarkInterface(Protocol):
    """A measurement of the three policies, on transient queues it deletes afterwards."""

    async def run(self, bus: BusPortInterface) -> dict[str, object]: ...

    @staticmethod
    def save(result: dict[str, object], path: Path) -> None: ...
