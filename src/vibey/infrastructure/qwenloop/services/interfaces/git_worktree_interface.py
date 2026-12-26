# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GitWorktree` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class GitWorktreeInterface(Protocol):
    def changed_line_counts(self, worktree: Path) -> tuple[tuple[str, int, int], ...]:
        """`(path, added, deleted)` for each tracked text file changed since the index."""
        ...

    def head_line_count(self, worktree: Path, path: str) -> int:
        """The lines `path` has at HEAD; 0 when HEAD has no such file."""
        ...

    def restore(self, worktree: Path, path: str) -> None:
        """Put `path` back as the index holds it."""
        ...
