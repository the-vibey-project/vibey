# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class FailoverKind(StrEnum):
    """The three records a failover writes, in the order they happen."""

    FAILED_OVER = "EngineFailedOver"
    PROBED = "EngineProbed"
    HANDED_BACK = "EngineHandedBack"
