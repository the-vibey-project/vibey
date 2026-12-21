# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CwdCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class CwdCmdInterface(Protocol):
    @staticmethod
    def cwd_cmd(directory: Path = ..., run_id: str | None = ...) -> None:
        """Queue a mid-run working-directory change at the next turn boundary."""
        ...
