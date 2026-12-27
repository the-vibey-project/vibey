# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What one look at the host said. `None` means unmeasured, never zero and never fine."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HostReading:
    free_fraction: float | None = None
    # 1.0 unthrottled down to 0.0, the operating system's own statement.
    thermal: float | None = None
    load_per_cpu: float | None = None
    # Pages written to swap since boot: a counter, not a rate.
    swapouts: int | None = None
    on_ac: bool | None = None
