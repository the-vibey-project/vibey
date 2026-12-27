# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ProjectFoldersInterface(Protocol):
    """Makes the folder a new project works in."""

    def make(self, path: Path) -> None:
        """Create `path` as a git repository with one commit. Raises `FileExistsError` when
        something is already there, and `OSError` when it cannot be made."""
        ...
