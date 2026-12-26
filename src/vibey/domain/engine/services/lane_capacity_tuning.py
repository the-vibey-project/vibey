# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from math import inf

from vibey.domain.engine.models.lane_capacity_band import LaneCapacityBand
from vibey.domain.engine.services.interfaces.lane_capacity_tuning_interface import (
    LaneCapacityTuningInterface,
)


class LaneCapacityTuning(LaneCapacityTuningInterface):
    """Picks a lane's next read prefetch from its measured read latencies. Stateless."""

    def __init__(self, band: LaneCapacityBand = LaneCapacityBand()) -> None:  # noqa: B008
        self._band = band

    def next_prefetch(self, *, current: int, read_latencies: Sequence[float]) -> int:
        band = self._band
        held = min(max(current, band.min_prefetch), band.max_prefetch)
        samples = self._usable(read_latencies)
        if len(samples) < band.min_samples:
            return held
        if self._p95(samples) <= band.target_p95_seconds:
            return min(held + band.step, band.max_prefetch)
        return max(held // 2, band.min_prefetch)

    def p95(self, read_latencies: Sequence[float]) -> float | None:
        samples = self._usable(read_latencies)
        return self._p95(samples) if samples else None

    @staticmethod
    def _usable(read_latencies: Sequence[float]) -> list[float]:
        return sorted(seconds for seconds in read_latencies if 0 < seconds < inf)

    @staticmethod
    def _p95(sorted_samples: Sequence[float]) -> float:
        """The nearest-rank 95th percentile, in integer arithmetic so no rank is rounded wrong."""
        rank = -(-95 * len(sorted_samples) // 100)
        return sorted_samples[rank - 1]
