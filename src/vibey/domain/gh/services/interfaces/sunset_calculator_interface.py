# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seams for the Sabbath window (sub-doctrine 8.i; vibey ADR-0016)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol


class SunsetCalculatorInterface(Protocol):
    """Computes sunset for a civil date at a place."""

    def sunset(self, day: date, latitude: float, longitude: float) -> datetime | None:
        """The UTC instant of sunset on `day`, or None when the sun does not set there."""
        ...
