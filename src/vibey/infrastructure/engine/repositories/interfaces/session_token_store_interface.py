# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SessionTokenStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class SessionTokenStoreInterface(Protocol):
    def write(self, folder: Path, token: str) -> Path: ...

    def read(self, path: Path) -> str: ...

    def remove(self, path: Path) -> bool: ...
