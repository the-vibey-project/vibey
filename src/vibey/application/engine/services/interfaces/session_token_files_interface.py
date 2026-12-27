# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class SessionTokenFilesInterface(Protocol):
    """The token file in a run's own folder (R1)."""

    def write(self, folder: Path, token: str) -> Path:
        """Writes `token` to `<folder>/web-token`, 0600, created exclusively and never through
        a symlink, and returns its path. Raises `SessionGrantRefused` when the file already
        exists, or `folder` is missing, a symlink, not a folder, not this account's or open to
        other accounts; an `OSError` while writing removes the file first."""
        ...

    def read(self, path: Path) -> str:
        """The token at `path`. Raises `FileNotFoundError` when it is not there, and
        `SessionGrantRefused` when it is a symlink, not a regular file, not this account's,
        open to other accounts, or empty."""
        ...

    def remove(self, path: Path) -> bool:
        """Removes the token file and says whether it is gone (already gone counts). A symlink
        or anything not a regular file at `path` is never followed or removed: `False`, as is a
        file that cannot be removed."""
        ...
