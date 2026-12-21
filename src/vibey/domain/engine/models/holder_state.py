# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class HolderState(StrEnum):
    """Whether whoever holds a piece of work is still there."""

    LIVE = "live"
    GONE = "gone"
    UNKNOWN = "unknown"
    """A PostgreSQL lease records only when it runs out, never why."""
