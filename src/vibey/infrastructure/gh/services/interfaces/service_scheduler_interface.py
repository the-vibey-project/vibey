# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ServiceScheduler` offers: interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ServiceSchedulerInterface(Protocol):
    def choose(self, declared: str, platform: str, what: str) -> tuple[str, str]:
        """`(scheduler, "")`, or `("", problem)` naming `what` when the platform has none."""
        ...
