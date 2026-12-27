# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BurnRate:
    """What the run has actually spent, for projecting what is left."""

    turns: int
    elapsed_seconds: float
    dollars: float = 0.0

    @property
    def dollars_per_turn(self) -> float | None:
        if self.turns <= 0:
            return None
        return self.dollars / self.turns
