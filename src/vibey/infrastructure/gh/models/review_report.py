# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewReport:
    """What one review did, for its outcome record: how many parts, how many attempts.
    Each request it made, and how long it took, is the review's `RequestLog` (the record's
    `requests`), kept apart because it must outlive a review that never returns one."""

    parts: int = 1
    attempts: int = 0
