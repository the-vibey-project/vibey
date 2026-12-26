# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for measuring one raw material's coordinates before a run (#134; ADR-0016).

`vibey-gh estimate` measures the fit's two coordinates itself. Every other coordinate comes
from a probe: one class per material, handed to `OperationEstimator` at construction. A
probe that cannot look returns its coordinates as unknown -- `value=None` with a `source`
saying exactly why -- and never a number it did not read (doctrine 10, sub-doctrine 10.f).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.coordinate import Coordinate
    from vibey.infrastructure.gh.services.interfaces.stage_interface import StageInterface


@runtime_checkable
class MaterialProbeInterface(Protocol):
    """Measures the coordinates of one material for the path a run must pass."""

    def measure(
        self, stages: Sequence[StageInterface], *, offline: bool, at: float
    ) -> tuple[Coordinate, ...]:
        """The coordinates this probe read for `stages`, each stamped `at`.

        A coordinate it could not read comes back with `value=None` and a `source` naming
        why. `offline` is the estimate's switch: a probe that would leave this machine does
        not while it is true, and says so. A failed reading is an answer, never a raise.
        """
        ...
