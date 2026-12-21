# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TimeParse` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class TimeParseInterface(Protocol):
    @staticmethod
    def parse_wind_down_at(spec: str, *, now: datetime) -> datetime:
        """Parse a --wind-down-at value into an absolute UTC deadline."""
        ...
