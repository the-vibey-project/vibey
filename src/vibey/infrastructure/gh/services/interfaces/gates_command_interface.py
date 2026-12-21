# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path
from typing import Protocol


class GatesCommandInterface(Protocol):
    def level(self, root: Path, *, event: str, base_ref: str) -> int: ...

    def list_levels(self, root: Path, *, level: str) -> int: ...
