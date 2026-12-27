# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The loop service process seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopServiceProcessInterface(Protocol):
    """One loop-service process's lifecycle."""

    async def start(self) -> None:
        """Start every component of this process's role."""
        ...

    async def run_forever(self) -> None:
        """Block until stopped."""
        ...

    async def stop(self, grace_seconds: float) -> None:
        """Drain in the reverse order of start."""
        ...
