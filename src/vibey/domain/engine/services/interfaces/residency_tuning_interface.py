# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the residency tuning rule.

Mirrors `vibey/domain/residency_tuning.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seam is declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.residency_bounds import ResidencyBounds


@runtime_checkable
class ResidencyTuningInterface(Protocol):
    """Derives residency bounds from measured model load and run seconds."""

    def bounds(
        self,
        *,
        load_seconds: Sequence[float],
        run_seconds: Sequence[float],
        defaults: ResidencyBounds,
    ) -> ResidencyBounds:
        """The tuned bounds, or `defaults` unchanged when there is too little evidence."""
        ...
