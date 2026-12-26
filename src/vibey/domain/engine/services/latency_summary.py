# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import math
from collections.abc import Sequence

from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.services.interfaces.latency_summary_interface import (
    LatencySummaryInterface,
)


class LatencySummary(LatencySummaryInterface):
    """Counts, errors, throughput and nearest-rank latency percentiles over one window.

    `samples` may be a sample of the calls: `count` then says how many there were and
    `slowest` the longest of them all, so neither figure is estimated."""

    _PERCENTILES = (
        (Metric.LATENCY_P50_SECONDS, 0.50),
        (Metric.LATENCY_P95_SECONDS, 0.95),
        (Metric.LATENCY_P99_SECONDS, 0.99),
        (Metric.LATENCY_MAX_SECONDS, 1.0),
    )

    def readings(
        self,
        samples: Sequence[float],
        *,
        errors: int,
        window_seconds: float,
        count: int | None = None,
        slowest: float | None = None,
    ) -> tuple[Reading, ...]:
        calls = len(samples) if count is None else count
        if errors < 0:
            raise ValueError("errors cannot be negative")
        if window_seconds < 0:
            raise ValueError("a window cannot be negative")
        found = [Reading(Metric.COUNT, calls), Reading(Metric.ERRORS, errors)]
        if window_seconds > 0:
            found.append(Reading(Metric.THROUGHPUT_PER_SECOND, calls / window_seconds))
        if samples:
            ordered = sorted(samples)
            for metric, share in self._PERCENTILES:
                rank = max(1, math.ceil(share * len(ordered)))
                value = ordered[rank - 1]
                if share == 1.0 and slowest is not None:
                    value = slowest
                found.append(Reading(metric, value))
        return tuple(found)
