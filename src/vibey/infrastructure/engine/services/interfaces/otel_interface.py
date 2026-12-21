# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Otel` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class OtelInterface(Protocol):
    @staticmethod
    def calculate_rotation_fairness(
        selections: Mapping[str, int], weights: Mapping[str, int]
    ) -> float:
        """Calculates Jain's Fairness Index over weighted selection ratios."""
        ...
