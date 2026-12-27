# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam for fitting the duration dilation φ from graded runs (ADR gh/0005; ADR-0016)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
    from vibey.infrastructure.gh.models.phi_fit import PhiFit
    from vibey.infrastructure.gh.models.run_outcome import RunOutcome


@runtime_checkable
class PhiFitterInterface(Protocol):
    """Fits one exponent per material, or says why there is no gradient yet."""

    def fit(self, pairs: Sequence[tuple[FeasibilityPrediction, RunOutcome | None]]) -> PhiFit:
        """The fit over the graded runs in `pairs`. An ungraded run never counts, and a fit
        that cannot be trusted comes back with `fitted=False` and the reason."""
        ...
