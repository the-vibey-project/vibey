# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind the files the host reads and writes in a worktree a session can write.

Shared by `ContainedFiles`, `PlainFiles` and `RefusingReads`, the three ways to read a worktree. Interfaces declare; they
never consume.
"""

from __future__ import annotations

from pathlib import Path
from typing import BinaryIO, Protocol, TextIO, runtime_checkable


@runtime_checkable
class WorktreeFilesInterface(Protocol):
    def read_text(self, path: Path, *, errors: str = "strict") -> str | None:
        """The file's text, or None when it does not exist."""
        ...

    def open_read(self, path: Path) -> BinaryIO | None:
        """The file open for reading bytes, or None when it does not exist."""
        ...

    def size(self, path: Path) -> int | None:
        """The file's size in bytes, or None when it does not exist."""
        ...

    def write_text(self, path: Path, text: str, *, exclusive: bool = False) -> None:
        """Write the file, creating its directories. `exclusive` refuses an existing file."""
        ...

    def open_write(self, path: Path) -> TextIO:
        """The file open for writing text (truncated), creating its directories."""
        ...
