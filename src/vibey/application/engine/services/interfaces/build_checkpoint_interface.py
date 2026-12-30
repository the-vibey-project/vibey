# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class BuildCheckpointInterface(Protocol):
    """A build item's work on its branch: commits what a run left, and reads what the
    branch changes against the base it was cut from."""

    async def commit(self, worktree_path: Path, message: str) -> str | None:
        """Stages and commits everything; the new commit's id, or `None` when there was
        nothing to commit."""
        ...

    async def changes(self, worktree_path: Path) -> tuple[str, ...] | None:
        """The files the branch changes against its recorded base, or `None` when no
        base is recorded, so nothing can be said."""
        ...

    async def diff(self, worktree_path: Path) -> str | None:
        """The committed diff against the recorded base, or `None` when there is none."""
        ...

    async def untracked(self, worktree_path: Path) -> tuple[str, ...]:
        """The files git neither tracks nor ignores."""
        ...

    async def discard(self, worktree_path: Path, paths: Sequence[str]) -> None:
        """Removes those of `paths` that are untracked. Tracked files are never touched."""
        ...
