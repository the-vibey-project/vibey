# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LatencySummary` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.reading import Reading


@runtime_checkable
class LatencySummaryInterface(Protocol):
    def readings(
        self,
        samples: Sequence[float],
        *,
        errors: int,
        window_seconds: float,
        count: int | None = None,
        slowest: float | None = None,
    ) -> tuple[Reading, ...]:
        """COUNT and ERRORS always; throughput and latency percentiles when there is data."""
        ...
