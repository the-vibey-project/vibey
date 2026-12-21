# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SnapshotCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class SnapshotCmdInterface(Protocol):
    @staticmethod
    def snapshot(run_id: str | None = ..., out: Path | None = ..., bundle: bool = ...) -> None:
        """Write a handoff snapshot for the active (or specified) run."""
        ...
