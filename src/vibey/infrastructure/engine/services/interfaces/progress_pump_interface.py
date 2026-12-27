# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    import asyncio


@runtime_checkable
class ProgressPumpInterface(Protocol):
    """A run's new `events.jsonl` lines, published in order (`vibey.run.progress/1`)."""

    async def pump_once(self) -> None:
        """Publish every complete line not yet published."""
        ...

    async def run(self, stop: asyncio.Event) -> None:
        """Pump until `stop` is set, then once more."""
        ...
