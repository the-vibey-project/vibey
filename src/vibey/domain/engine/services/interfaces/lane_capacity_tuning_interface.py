# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for tuning a surface lane's read concurrency.

Mirrors `vibey/domain/lane_capacity.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable


@runtime_checkable
class LaneCapacityTuningInterface(Protocol):
    """Chooses a lane's next read prefetch from its measured read latencies."""

    def next_prefetch(self, *, current: int, read_latencies: Sequence[float]) -> int:
        """Up by a step while p95 latency is under target, halved when over, unchanged (but
        clamped to the band) without enough samples."""
        ...

    def p95(self, read_latencies: Sequence[float]) -> float | None:
        """The percentile the rule decides on, or None with no usable sample."""
        ...
