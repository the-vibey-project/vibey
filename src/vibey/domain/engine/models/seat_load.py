# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SeatLoad:
    """One seat's backlog as the caller measured it: ready messages, and the age of the
    oldest one in seconds (None when unknown, e.g. just after a restart)."""

    seat: str
    depth: int
    oldest_wait_seconds: float | None
