# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class TrackedFilesInterface(Protocol):
    async def of(self, root: Path) -> tuple[str, ...]:
        """Every tracked path of the checkout at `root`, or nothing where it is none."""
        ...
