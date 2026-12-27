# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class RemoteState(StrEnum):
    """Where a dispatched command is."""

    QUEUED = "queued"
    """Dispatched; the forge has not shown its run yet, or has not started it."""
    RUNNING = "running"
    """Its run is on a runner."""
    DONE = "done"
    """The command ran; its exit code, output and errors are in the report."""
    FAILED = "failed"
    """The run ended without a report: the runner, not the command, failed."""
