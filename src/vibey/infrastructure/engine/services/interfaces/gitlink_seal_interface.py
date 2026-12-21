# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class GitlinkSealInterface(Protocol):
    @property
    def path(self) -> Path:
        """The `.git` file it keeps."""
        ...

    def quarantine(self) -> None:
        """Move the `.git` file aside so host `git` fails in this worktree until `restore`."""
        ...

    def restore(self) -> bool:
        """Put the worktree's `.git` file back as it was taken; True when it had been changed."""
        ...
