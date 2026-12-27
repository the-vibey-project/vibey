# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
from collections.abc import Mapping

from vibey.infrastructure.engine.services.interfaces.otel_interface import OtelInterface


class Otel(OtelInterface):
    """OpenTelemetry tracing and metrics instrumentation (Milestone 8 task 8.3)."""

    _LOG = logging.getLogger(__name__)

    @staticmethod
    def calculate_rotation_fairness(
        selections: Mapping[str, int], weights: Mapping[str, int]
    ) -> float:
        """Calculates Jain's Fairness Index over weighted selection ratios.

        Returns a score in [0.0, 1.0], where 1.0 is perfectly fair relative
        to declared rotation weights.
        """
        keys = set(selections.keys()) | set(weights.keys())
        if not keys:
            return 1.0

        ratios: list[float] = []
        for k in keys:
            w = float(weights.get(k, 1))
            if w <= 0:
                w = 1.0
            x = float(selections.get(k, 0))
            ratios.append(x / w)

        total_ratio = sum(ratios)
        if total_ratio == 0:
            return 1.0

        sum_sq = sum(r * r for r in ratios)
        n = len(ratios)
        fairness = (total_ratio * total_ratio) / (n * sum_sq)
        return min(max(fairness, 0.0), 1.0)
