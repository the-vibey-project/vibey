# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared limits of the evidence factor."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvidenceBand:
    floor: float = 0.5
    ceiling: float = 1.5
    min_samples: int = 20
    # How much of the factor is success rate; the rest is latency.
    success_share: float = 0.5

    def __post_init__(self) -> None:
        if not 0 < self.floor <= 1:
            raise ValueError("floor must be above 0 and at most 1")
        if self.ceiling < 1:
            raise ValueError("ceiling must be at least 1")
        if self.min_samples < 1:
            raise ValueError("min_samples must be at least 1")
        if not 0 <= self.success_share <= 1:
            raise ValueError("success_share must be between 0 and 1")
