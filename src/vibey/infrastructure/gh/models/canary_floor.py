# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CanaryFloor:
    """What a measurement must show before an approver may lean on the review."""

    min_recall_lower_bound: float
    max_false_positive_upper_bound: float
    max_age_days: int = 14
