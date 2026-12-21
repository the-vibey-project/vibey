# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The driver failover's seams (ADR-0070): the worktree, the driver's own append-only
ledger, the processes it starts, and the one service the hook and the probe call.

Mirrors `vibey/application/driver_failover.py` (ADR-0016). Interfaces declare; they
never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.repo_snapshot import RepoSnapshot
    from vibey.application.engine.contracts.transcript_digest import TranscriptDigest


@runtime_checkable
class DriverWorkspacePortInterface(Protocol):
    """The worktree and Claude Code's transcript, read and written through one seam."""

    def digest(self, path: str) -> TranscriptDigest | None:
        """The file's SHA-256 and line count; None when it cannot be read."""
        ...

    def copy_transcript(self, path: str, cwd: str, name: str) -> str:
        """Copies the transcript under `<cwd>/.vibey/driver/` and returns the copy's path."""
        ...

    def repo(self, cwd: str) -> RepoSnapshot: ...

    def commits_since(self, cwd: str, sha: str) -> tuple[str, ...]: ...

    def write_brief(self, cwd: str, name: str, text: str) -> str:
        """Writes the brief under `<cwd>/.vibey/driver/` and returns its path."""
        ...
