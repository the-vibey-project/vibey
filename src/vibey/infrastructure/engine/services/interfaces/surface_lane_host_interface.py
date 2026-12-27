# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One surface lane's lifecycle: lease, consume, tick, drain (draft ADR-0047, sub-doctrine 8.f)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    import asyncio


@runtime_checkable
class SurfaceLaneHostInterface(Protocol):
    async def run(self, stop: asyncio.Event) -> int:
        """Serve the lane until ``stop`` is set or its lease is lost; return the exit code."""
        ...
