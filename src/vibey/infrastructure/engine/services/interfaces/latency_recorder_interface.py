# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where a surface operation's latency is recorded."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LatencyRecorderInterface(Protocol):
    def record(self, operation: str, seconds: float, *, error: bool) -> None:
        """Add one sample for `operation`."""
        ...
