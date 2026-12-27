# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ResidentSeatSchedulerInterface(Protocol):
    """Keeps one seat's model resident and switches only between runs (ADR-0046 §4)."""

    @property
    def resident_seat(self) -> str:
        """The seat that consumes."""
        ...

    @property
    def resident_model(self) -> str:
        """The resident seat's model."""
        ...

    async def start(self) -> None:
        """Declare every seat and consume the resident one."""
        ...

    async def on_run_finished(self, seat: str) -> None:
        """Count a finished run of the resident seat, then tick."""
        ...

    async def tick(self) -> str | None:
        """Switch when the schedule says so; return the new seat, else None."""
        ...

    async def run_forever(self) -> None:
        """Tick on the configured interval until stopped."""
        ...

    async def stop(self) -> None:
        """End `run_forever`."""
        ...
