# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The time between two instants, when both are known."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class ElapsedMillisecondsInterface(Protocol):
    def between(self, start: datetime | None, end: datetime | None) -> int | None:
        """Whole milliseconds from `start` to `end`, or None when either is unknown."""
        ...
