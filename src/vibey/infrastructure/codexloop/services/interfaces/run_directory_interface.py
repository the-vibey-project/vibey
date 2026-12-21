# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunDirectory` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.services.interfaces.handoff_marker_interface import (
        HandoffMarkerInterface,
    )


@runtime_checkable
class RunDirectoryInterface(Protocol):
    @staticmethod
    def validate_run_id(run_id: str) -> str:
        """Reject run ids that would escape or hide inside ``runs/``."""
        ...

    @classmethod
    def create(cls, runs_root: Path, *, run_id: str | None = ...) -> RunDirectoryInterface:
        """Create -- or reopen -- a run directory."""
        ...

    def ensure_layout(self) -> None: ...

    def update_meta(self, values: dict[str, object]) -> None:
        """Merge non-secret effective settings into the run metadata."""
        ...

    @staticmethod
    def runs_root_for(cwd: Path) -> Path: ...

    @staticmethod
    def write_handoff_marker(run_root: Path, marker: HandoffMarkerInterface) -> None:
        """Write handoff marker to runs/<run_id>/handoff.json."""
        ...
