# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for ordering what to repair first from a fitted φ (ADR gh/0005; ADR-0016)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.coordinate import Coordinate
    from vibey.infrastructure.gh.models.phi_fit import PhiFit
    from vibey.infrastructure.gh.models.repair_candidate import RepairCandidate


@runtime_checkable
class RepairRankerInterface(Protocol):
    """Ranks the measured coordinates below peak, or returns nothing without a fit."""

    def rank(
        self, coordinates: Sequence[Coordinate], fit: PhiFit, *, shortfalls: Sequence[str] = ()
    ) -> tuple[RepairCandidate, ...]: ...

    def measure_first(self, coordinates: Sequence[Coordinate]) -> tuple[str, ...]:
        """The unknown coordinates: they have no derivative until measured."""
        ...
