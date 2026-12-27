# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The repair ranking: `∂ln T/∂d_i = k_m / (x_i - floor)` (ADR gh/0005, #1561)."""

from __future__ import annotations

from collections.abc import Sequence

from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.phi_fit import PhiFit
from vibey.infrastructure.gh.models.repair_candidate import RepairCandidate
from vibey.infrastructure.gh.services.interfaces.repair_ranker_interface import (
    RepairRankerInterface,
)


class RepairRanker(RepairRankerInterface):
    """Measured feasibility shortfalls first, then the other measured coordinates below
    peak by derivative. Without a trusted fit there is no ranking at all."""

    def rank(
        self, coordinates: Sequence[Coordinate], fit: PhiFit, *, shortfalls: Sequence[str] = ()
    ) -> tuple[RepairCandidate, ...]:
        if not fit.fitted:
            return ()
        exponents = dict(fit.exponents)
        found: dict[str, RepairCandidate] = {}
        for coordinate in coordinates:
            value = coordinate.value
            if value is None or (value >= 1.0 and coordinate.name not in shortfalls):
                continue
            k = exponents.get(coordinate.material)
            derivative = None if k is None else k / max(value - fit.floor, fit.epsilon)
            found[coordinate.name] = RepairCandidate(coordinate.name, value, k, derivative)
        first = [found.pop(name) for name in dict.fromkeys(shortfalls) if name in found]
        rest = [c for c in found.values() if c.derivative is not None and c.derivative > 0]
        return (*first, *sorted(rest, key=lambda c: (-(c.derivative or 0.0), c.coordinate)))

    def measure_first(self, coordinates: Sequence[Coordinate]) -> tuple[str, ...]:
        return tuple(c.name for c in coordinates if c.value is None)
