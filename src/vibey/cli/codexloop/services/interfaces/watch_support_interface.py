# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WatchSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class WatchSupportInterface(Protocol):
    @staticmethod
    def watch(
        run_id: str | None = ..., replay: bool = ..., follow: bool = ..., interval: float = ...
    ) -> None:
        """Show a snapshot of persisted run state."""
        ...
