# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ResponseCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ResponseCmdInterface(Protocol):
    @staticmethod
    def copy(ctx: Any, run_id: str | None = ...) -> None: ...

    @staticmethod
    def good(note: str = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def bad(note: str = ..., run_id: str | None = ...) -> None: ...

    @staticmethod
    def retry(run_id: str | None = ...) -> None: ...
