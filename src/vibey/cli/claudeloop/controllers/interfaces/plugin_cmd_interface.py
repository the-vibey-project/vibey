# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PluginCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class PluginCmdInterface(Protocol):
    @staticmethod
    def add(name: str = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def rm(name: str = ..., run_id: str | None = ...) -> None: ...
