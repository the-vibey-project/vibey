# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import Enum, auto


class Phase(Enum):
    PREFLIGHT = auto()
    RUNNING = auto()
    WAITING = auto()
    PROBING = auto()
    COMPLETE = auto()
    FAILED = auto()
    HANDOFF = auto()
