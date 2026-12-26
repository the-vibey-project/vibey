# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract of the working-tree digest. Interfaces declare; they never consume."""

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class WorkingTreeDigestInterface(Protocol):
    """A digest of what a test run in `cwd` would read."""

    async def digest(self, cwd: Path) -> str:
        """Equal digests mean the same tree; a tree git cannot see never matches anything."""
        ...
