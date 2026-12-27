# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AttachCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class AttachCmdInterface(Protocol):
    @staticmethod
    def attach(path: Path = ..., run_id: str | None = ...) -> None:
        """Attach a file or directory to the active run."""
        ...

    @staticmethod
    def unattach(name: str = ..., run_id: str | None = ...) -> None:
        """Remove an attachment from the active run."""
        ...
