# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `StopSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class StopSupportInterface(Protocol):
    @staticmethod
    def stop(run_id: str | None = ..., cwd_dir: Path | None = ...) -> None:
        """Request a soft stop of the active (or specified) run."""
        ...
