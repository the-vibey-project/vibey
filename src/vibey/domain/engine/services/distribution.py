# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.distribution_interface import DistributionInterface


@dataclass(frozen=True, slots=True)
class Distribution(DistributionInterface):
    """One sample's count and nearest-rank order statistics. An empty sample is
    unknown -- count 0, every statistic None -- never zero (sub-doctrine 10.f)."""

    count: int
    minimum: float | None
    median: float | None
    p90: float | None
    maximum: float | None

    @classmethod
    def of(cls, values: Sequence[float]) -> "Distribution":
        ordered = sorted(values)
        if not ordered:
            return cls(0, None, None, None, None)
        return cls(
            len(ordered),
            ordered[0],
            cls._nearest_rank(ordered, 50),
            cls._nearest_rank(ordered, 90),
            ordered[-1],
        )

    @staticmethod
    def _nearest_rank(ordered: Sequence[float], percent: int) -> float:
        # The nearest-rank rule of lane `gap-measure-domain`'s `LatencySummary`, stated here in
        # integer arithmetic because that class emits latency readings, not a dollar
        # distribution; one shared order-statistics helper replaces both when it exists (10.e).
        rank = max(1, -(-len(ordered) * percent // 100))
        return ordered[rank - 1]
