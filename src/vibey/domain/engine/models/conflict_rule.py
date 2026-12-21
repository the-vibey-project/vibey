# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class ConflictRule(StrEnum):
    """What a row two ends changed differently becomes."""

    NEWEST = "newest"
    MINE = "mine"
    THEIRS = "theirs"
    REFUSE = "refuse"
