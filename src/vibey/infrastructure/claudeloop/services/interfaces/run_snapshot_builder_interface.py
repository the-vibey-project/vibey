# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunSnapshotBuilder` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.services.interfaces.snapshot_ref_interface import (
        SnapshotRefInterface,
    )


@runtime_checkable
class RunSnapshotBuilderInterface(Protocol):
    @staticmethod
    def sanitize_cwd_for_project_dir(cwd: str) -> str:
        """Claude Code project dir slug: every ``/`` becomes ``-`` (best-effort)."""
        ...

    @staticmethod
    def claude_projects_dir(*, home: Path | None = ...) -> Path: ...

    @staticmethod
    def locate_claude_transcript(
        *, session_id: str | None, cwd: str | None, home: Path | None = ...
    ) -> dict[str, Any]:
        """Best-effort locate a Claude Code ``*.jsonl`` transcript for this session."""
        ...

    def emit(
        self, reason: Any, *, context: dict[str, Any] | None = ..., bundle: bool | None = ...
    ) -> SnapshotRefInterface | None: ...
