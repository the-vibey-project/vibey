# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SnapshotSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SnapshotSupportInterface(Protocol):
    @staticmethod
    def snapshot(
        ctx: Any, name: str | None = ..., run_id: str | None = ..., restore: str | None = ...
    ) -> None:
        """Create or restore a filesystem snapshot for the active run."""
        ...
