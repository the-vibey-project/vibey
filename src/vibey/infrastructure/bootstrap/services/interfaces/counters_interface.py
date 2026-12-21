# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Counters` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class CountersInterface(Protocol):
    @staticmethod
    def bump_counter(name: str, n: int = ...) -> None:
        """Thread-safe increment. Never raises."""
        ...

    @staticmethod
    def counter_snapshot() -> dict[str, int]:
        """Return a copy of the counter map."""
        ...
