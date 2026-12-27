# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ArtifactCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ArtifactCmdInterface(Protocol):
    @staticmethod
    def list_cmd(run_id: str | None = ...) -> None: ...

    @staticmethod
    def get(name: str = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def put(name: str = ..., source: Path = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def rm(name: str = ..., run_id: str | None = ...) -> None: ...
