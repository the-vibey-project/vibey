# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `GitOriginReader` offers: the clone's origin, from files only."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class GitOriginReaderInterface(Protocol):
    """Reads files only: it never starts a process."""

    def origin_url(self, root: Path) -> str:
        """The `origin` remote's url of the clone holding `root`, or `""`."""
        ...

    def host_of(self, url: str) -> str:
        """The lower-cased host a git url names, or `""` for a local path."""
        ...
