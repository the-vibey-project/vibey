# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WindDownCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class WindDownCmdInterface(Protocol):
    @staticmethod
    def wind_down(run_id: str | None = ..., reason: str = ..., cwd_dir: Path | None = ...) -> None:
        """Ask the active (or specified) run to hand off at its next natural break."""
        ...
