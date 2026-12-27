# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class BuildCheckpointInterface(Protocol):
    """Commits a worktree's work at an ULTRA checkpoint (ADR-0063)."""

    async def commit(self, worktree_path: Path, message: str) -> str | None:
        """Stages and commits everything; the new commit's id, or `None` when there was
        nothing to commit."""
        ...
