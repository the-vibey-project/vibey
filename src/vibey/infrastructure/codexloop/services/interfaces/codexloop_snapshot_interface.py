# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CodexloopSnapshot` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class CodexloopSnapshotInterface(Protocol):
    @staticmethod
    def create_snapshot(*, cwd: Path, dest: Path) -> Path:
        """Copy ``cwd`` into ``dest``, skipping control-plane and ``.git`` dirs."""
        ...

    @staticmethod
    def restore_snapshot(*, snapshot: Path, cwd: Path) -> None:
        """Restore files from ``snapshot`` into ``cwd`` (does not delete extras)."""
        ...
