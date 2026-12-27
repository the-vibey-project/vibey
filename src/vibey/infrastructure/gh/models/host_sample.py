# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HostSample:
    """One reading: wired memory, the free share, and the cumulative swap counters."""

    at: float
    wired_bytes: int
    free_percent: float | None
    swapins: int
    swapouts: int
    page_bytes: int
    readable: bool = True
