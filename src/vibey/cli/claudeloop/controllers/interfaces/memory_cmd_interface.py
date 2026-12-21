# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MemoryCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class MemoryCmdInterface(Protocol):
    @staticmethod
    def list_cmd(run_id: str | None = ...) -> None: ...

    @staticmethod
    def get(name: str = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def set_cmd(name: str = ..., body: str = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def rm(name: str = ..., run_id: str | None = ...) -> None: ...
