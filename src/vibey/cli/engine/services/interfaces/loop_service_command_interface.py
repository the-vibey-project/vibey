# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What `LoopServiceCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopServiceCommandInterface(Protocol):
    """One loop-service process, run until it is told to drain."""

    async def run(self, *, loop: str, role: str, seats: Sequence[str], capacity: int | None) -> int:
        """Serve the loop and return the process's exit code."""
        ...
