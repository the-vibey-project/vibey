# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for the paid-defaults catalogue.

Mirrors `vibey/domain/paid_defaults.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seams are declared over are imported under TYPE_CHECKING
only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.paid_surface import PaidSurface


@runtime_checkable
class PaidDefaultInterface(Protocol):
    surface: PaidSurface

    product: str

    adapter: str

    role: str

    def explain(self, declared: str) -> str:
        """The default and the rule that chose it, for a message to the operator."""
        ...
