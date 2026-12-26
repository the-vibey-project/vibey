# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class PredictionTrackRecord:
    """How the recorded feasibility predictions have turned out."""

    hits: int
    misses: int
    ungraded: int
    pending: int

    def to_dict(self) -> dict[str, int]:
        return asdict(self)
