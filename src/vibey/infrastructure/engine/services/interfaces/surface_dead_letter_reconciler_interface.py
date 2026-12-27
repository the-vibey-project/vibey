# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Turns a lane's dead queue into rows a person can read."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SurfaceDeadLetterReconcilerInterface(Protocol):
    async def drain(self) -> int:
        """Drain up to one batch; how many messages were completed."""
        ...
