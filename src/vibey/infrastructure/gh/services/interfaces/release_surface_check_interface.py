# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path
from typing import Protocol


class ReleaseSurfaceCheckInterface(Protocol):
    """Says what a built channel site is missing of its one paper and one book."""

    def problems(self, site: Path, *, paper: bool, book: bool) -> tuple[str, ...]: ...
