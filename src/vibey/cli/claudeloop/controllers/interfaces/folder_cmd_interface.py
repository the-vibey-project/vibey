# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FolderCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class FolderCmdInterface(Protocol):
    @staticmethod
    def add(path: Path = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def rm(path: Path = ..., run_id: str | None = ...) -> None: ...
