# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class RunnerParallelismInterface(Protocol):
    """How a platform's production runner is told how many runs to serve at once, and
    restarted so it takes effect (macOS: the app; Linux: systemd, #1116)."""

    def current(self) -> int | None:
        """The parallelism the runner is set to, or `None` when it states none (its default)."""
        ...

    def apply(self, parallel: int) -> None:
        """Set the runner's parallelism and restart it, returning once it answers again."""
        ...
