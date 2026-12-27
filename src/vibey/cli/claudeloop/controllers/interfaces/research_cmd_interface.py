# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ResearchCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ResearchCmdInterface(Protocol):
    @staticmethod
    def start(query: str = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def status(ctx: Any, run_id: str | None = ...) -> None: ...
