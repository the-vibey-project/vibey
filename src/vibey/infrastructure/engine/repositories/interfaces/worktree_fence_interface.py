# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The worktree fence seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path
    from uuid import UUID

    from vibey.infrastructure.engine.models.fence_decision import FenceDecision
    from vibey.infrastructure.engine.models.fence_holder import FenceHolder


@runtime_checkable
class WorktreeFenceInterface(Protocol):
    """One run at a time in a worktree, across both loops (ADR-0046 §6)."""

    def acquire(self, cwd: Path, holder: FenceHolder) -> FenceDecision:
        """Take the worktree for `holder`, or say why not."""
        ...

    def release(self, cwd: Path, run_id: UUID) -> bool:
        """Give it up; False, changing nothing, when `run_id` does not hold it."""
        ...

    def high_water(self, cwd: Path, key: str) -> int | None:
        """The highest attempt seen for `key`, when one was."""
        ...
