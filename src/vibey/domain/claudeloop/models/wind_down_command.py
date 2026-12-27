# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WindDownCommand:
    """Request a handoff at the next natural break.

    Deliberately weaker than StopCommand, which is honoured immediately. A
    wind-down lets the turn in flight finish so the handoff artifacts describe
    a consistent point -- that difference is the whole distinction between a
    stop and a soft stop.

    It also breaks an in-progress capacity wait: a supervisor that decides to
    rotate away from a runner sitting on a two-hour rate-limit window should
    not have to wait out the window to do it.
    """

    reason: str = "operator"
