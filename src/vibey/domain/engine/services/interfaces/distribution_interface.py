# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class DistributionInterface(Protocol):
    """One sample's count and nearest-rank order statistics. An empty sample is
    unknown (count 0, every statistic None), never zero."""

    count: int

    minimum: float | None

    median: float | None

    p90: float | None

    maximum: float | None
