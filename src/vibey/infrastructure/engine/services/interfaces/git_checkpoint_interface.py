# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of `infrastructure/git/checkpoint.py` (ADR-0016). Interfaces declare; they
never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class GitCheckpointInterface(Protocol):
    """Commits a build worktree's work and reads what its branch changes."""

    async def commit(self, worktree_path: Path, message: str) -> str | None:
        """The new commit's id, or `None` when there was nothing to commit. Raises
        `GitCheckpointError` when a git step fails."""
        ...

    async def changes(self, worktree_path: Path) -> tuple[str, ...] | None:
        """The files changed since the branch's recorded base, or `None` without one."""
        ...

    async def diff(self, worktree_path: Path) -> str | None:
        """The diff since the branch's recorded base, or `None` without one."""
        ...
