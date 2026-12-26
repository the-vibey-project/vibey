# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PressureReading:
    """How hard this machine is working, as it states it. `None` is never a guess."""

    # What a new process could get over the machine's or the cgroup's total, 0.0 to 1.0.
    free_fraction: float | None
    # Pages written to swap since boot: a counter, not a rate.
    swapouts: int | None
    load_1m: float | None
    # Logical CPUs this process may use; a cgroup quota can make it fractional.
    cpus: float | None
    # 1.0 unthrottled down to 0.0, the operating system's own statement.
    thermal: float | None
    platform: str
