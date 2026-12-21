# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A surface lane's read concurrency chosen from its measured read latency (ADR-0047 section 4).

Reads run concurrently up to a prefetch. It started as a fixed default, but sub-doctrine 8.g names
lane capacity among the settings chosen from live evidence, so this rule derives it from the
measured read latencies: additive increase while the 95th-percentile latency stays under a target,
multiplicative decrease (halving) when it overshoots, and no change without enough evidence. The
write queue's prefetch stays 1 -- FIFO writes are what make replay safe -- so it is never tuned.

Pure: the samples come from the caller; nothing here reads a clock or a ledger.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import inf
from typing import Final

from vibey.domain.engine.interfaces.lane_capacity_interface import LaneCapacityTuningInterface


@dataclass(frozen=True, slots=True)
class LaneCapacityBand:
    """How far, and from how much evidence, a lane's read prefetch may move."""

    min_prefetch: int = 1
    max_prefetch: int = 256
    target_p95_seconds: float = 0.050
    step: int = 8
    min_samples: int = 50

    def __post_init__(self) -> None:
        if self.min_prefetch < 1:
            raise ValueError(f"min_prefetch must be at least 1, got {self.min_prefetch}")
        if self.max_prefetch < self.min_prefetch:
            raise ValueError(
                f"max_prefetch {self.max_prefetch} must not be below min_prefetch "
                f"{self.min_prefetch}"
            )
        if self.target_p95_seconds <= 0:
            raise ValueError(f"target_p95_seconds must be positive, got {self.target_p95_seconds}")
        if self.step < 1:
            raise ValueError(f"step must be at least 1, got {self.step}")
        if self.min_samples < 1:
            raise ValueError(f"min_samples must be at least 1, got {self.min_samples}")


class LaneCapacityTuning:
    """Picks a lane's next read prefetch from its measured read latencies. Stateless."""

    def __init__(self, band: LaneCapacityBand = LaneCapacityBand()) -> None:  # noqa: B008
        self._band = band

    def next_prefetch(self, *, current: int, read_latencies: Sequence[float]) -> int:
        band = self._band
        held = min(max(current, band.min_prefetch), band.max_prefetch)
        samples = sorted(seconds for seconds in read_latencies if 0 < seconds < inf)
        if len(samples) < band.min_samples:
            return held
        if self._p95(samples) <= band.target_p95_seconds:
            return min(held + band.step, band.max_prefetch)
        return max(held // 2, band.min_prefetch)

    @staticmethod
    def _p95(sorted_samples: Sequence[float]) -> float:
        """The nearest-rank 95th percentile, in integer arithmetic so no rank is rounded wrong."""
        rank = -(-95 * len(sorted_samples) // 100)
        return sorted_samples[rank - 1]


LANE_CAPACITY: Final[LaneCapacityTuningInterface] = LaneCapacityTuning()
"""The tuning under the default band. Stateless, so one instance serves."""
