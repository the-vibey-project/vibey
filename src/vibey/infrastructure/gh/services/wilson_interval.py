# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math

from vibey.infrastructure.gh.services.interfaces.wilson_interval_interface import (
    WilsonIntervalInterface,
)


class WilsonInterval(WilsonIntervalInterface):
    """Implements `WilsonIntervalInterface`.

    Wilson rather than the normal approximation because the counts here are small and the
    rates near the ends: at 0 of 14 the normal interval is the single point 0, which says a
    false positive is impossible; Wilson says it could still be up to ~21%."""

    def bounds(self, k: int, n: int, z: float) -> tuple[float, float] | None:
        if n <= 0:
            return None
        p = k / n
        z2 = z * z
        centre = (p + z2 / (2 * n)) / (1 + z2 / n)
        half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
        return max(0.0, centre - half), min(1.0, centre + half)

    def confidence(self, z: float) -> float:
        return math.erf(z / math.sqrt(2))
