# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cache lane's executor."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.surface_executor_interface import (
    SurfaceExecutorInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.cache_lane_stats import CacheLaneStats


@runtime_checkable
class CacheLaneHandlerInterface(SurfaceExecutorInterface, Protocol):
    def stats(self) -> CacheLaneStats:
        """The counters since the last reset."""
        ...

    def reset_stats(self) -> None:
        """Start the next interval's counters."""
        ...
