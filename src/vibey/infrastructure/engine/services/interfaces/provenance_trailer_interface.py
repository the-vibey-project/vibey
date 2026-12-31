# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ProvenanceTrailerInterface(Protocol):
    def of(self, worktree_path: Path) -> str | None:
        """The trailer the repository at this checkout declares, or None."""
        ...

    def signed(self, worktree_path: Path, message: str) -> str:
        """`message` with that trailer, when there is one."""
        ...
