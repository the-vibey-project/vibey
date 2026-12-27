# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol


class SabbathLanesInterface(Protocol):
    """Lanes paused for the Sabbath, each with the command that resumes it."""

    def register(self, name: str, command: Sequence[str], cwd: str | None = ...) -> Path: ...

    def pending(self) -> list[tuple[str, list[str], str | None]]: ...

    def resume(self) -> list[str]: ...
