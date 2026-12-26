# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasurementTicker` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    import asyncio


@runtime_checkable
class MeasurementTickerInterface(Protocol):
    async def tick(self) -> int:
        """One round over every source; how many measurements were recorded."""
        ...

    async def run(self, stop: asyncio.Event) -> None:
        """Tick every period until `stop` is set."""
        ...
