# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import Enum, auto


class ErrorClass(Enum):
    """Coarse classification of vendor error codes / types."""

    AUTH = auto()
    QUOTA = auto()
    WINDOW = auto()
    THROTTLE = auto()
    TRANSIENT = auto()
    FATAL = auto()
    UNKNOWN = auto()
