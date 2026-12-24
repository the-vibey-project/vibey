# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class SurfaceOperationState(StrEnum):
    """Where a guarded surface operation stands."""

    STARTED = "started"
    DONE = "done"
    FAILED = "failed"
    PARKED = "parked"
