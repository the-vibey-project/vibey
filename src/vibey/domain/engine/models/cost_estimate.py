# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CostEstimate:
    amount: float
    """US dollars. Never negative, never non-finite: a spend figure that cannot be added
    to a ledger is refused where it is made."""

    def __post_init__(self) -> None:
        if not math.isfinite(self.amount) or self.amount < 0:
            raise ValueError("a cost estimate must be a finite, non-negative amount")

    @property
    def is_free(self) -> bool:
        return self.amount == 0
