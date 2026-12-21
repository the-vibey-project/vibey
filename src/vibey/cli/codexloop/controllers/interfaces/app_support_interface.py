# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AppSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class AppSupportInterface(Protocol):
    @staticmethod
    def main_callback(
        version: bool = ...,
        verbose: int = ...,
        quiet: bool = ...,
        log_level: str | None = ...,
        log_file: Path | None = ...,
    ) -> None: ...

    @staticmethod
    def main() -> None: ...
