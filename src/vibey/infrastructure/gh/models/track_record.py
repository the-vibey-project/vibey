# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TrackRecord:
    """How an estimator has done on record, over the grades that had something to judge."""

    graded: int
    ungraded: int
    mean_error: float | None
    mean_abs_error: float | None
