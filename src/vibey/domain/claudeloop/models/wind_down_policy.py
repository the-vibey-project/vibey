# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True, slots=True)
class WindDownPolicy:
    """When to stop early.

    ``enabled`` defaults to False on purpose. A predictive stop shipped without
    real forecast data to tune it against is a guess applied to every run; the
    first release only measures.
    """

    enabled: bool = False
    headroom_floor: float = 0.15
    min_turns_reserve: int = 2
    max_staleness: timedelta = timedelta(minutes=15)
