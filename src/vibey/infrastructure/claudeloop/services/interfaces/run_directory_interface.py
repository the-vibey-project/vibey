# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunDirectory` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.interfaces.handoff_marker_interface import (
        HandoffMarkerInterface,
    )
    from vibey.infrastructure.claudeloop.models.run_meta import RunMeta


@runtime_checkable
class RunDirectoryInterface(Protocol):
    @classmethod
    def create(
        cls, runs_root: Path, *, cwd: Path, plan_path: Path | None = ..., run_id: str | None = ...
    ) -> RunDirectoryInterface:
        """Create a fresh run directory."""
        ...

    @classmethod
    def open_existing(cls, path: Path) -> RunDirectoryInterface: ...

    def write_meta(self, meta: RunMeta) -> None: ...

    def read_meta(self) -> RunMeta: ...

    def update_meta(self, **kwargs: Any) -> RunMeta: ...

    def write_stop_summary(self, markdown: str) -> Path: ...

    @property
    def handoff_marker_path(self) -> Path: ...

    def write_handoff_marker(self, marker: HandoffMarkerInterface) -> Path:
        """Write the marker atomically, as the last act of a wind-down."""
        ...

    @property
    def resources_root(self) -> Path: ...

    @property
    def snapshots_root(self) -> Path: ...
