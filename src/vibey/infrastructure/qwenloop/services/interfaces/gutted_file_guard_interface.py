# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GuttedFileGuard` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class GuttedFileGuardInterface(Protocol):
    def restore_gutted(self, worktree: Path) -> tuple[str, ...]:
        """Restore every gutted tracked file of `worktree` and name the ones restored."""
        ...
