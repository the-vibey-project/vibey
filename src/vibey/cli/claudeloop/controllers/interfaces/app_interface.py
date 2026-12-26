# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `App` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AppInterface(Protocol):
    @staticmethod
    def api_stub() -> None:
        """Show the generated API command tree."""
        ...

    @staticmethod
    def main_callback(
        version: bool = ...,
        verbose: int = ...,
        quiet: bool = ...,
        log_level: str | None = ...,
        log_file: Path | None = ...,
    ) -> None: ...

    @staticmethod
    def main(
        argv: list[str] | None = ...,
        *,
        api_group: Callable[[], Any] | None = ...,
        run: Callable[..., object] | None = ...,
    ) -> int: ...
