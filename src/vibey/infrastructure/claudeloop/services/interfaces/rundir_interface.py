# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Rundir` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.services.interfaces.run_directory_interface import (
        RunDirectoryInterface,
    )


@runtime_checkable
class RundirInterface(Protocol):
    @staticmethod
    def validate_run_id(run_id: str) -> str:
        """Reject run ids that would escape or hide inside ``runs/``."""
        ...

    @staticmethod
    def runs_root_for(cwd: Path) -> Path: ...

    @staticmethod
    def list_run_directories(cwd: Path) -> Sequence[RunDirectoryInterface]: ...

    @staticmethod
    def resolve_run_directory(cwd: Path, run_id: str | None = ...) -> RunDirectoryInterface:
        """Resolve an explicit run id, else the most recent active (live pid) run."""
        ...
