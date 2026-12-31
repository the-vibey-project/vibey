# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class RetiredWorktreesInterface(Protocol):
    """Removes a work item's worktree once its branch is integrated. The branch is
    kept; only the checkout goes. Idempotent: an item with no worktree is a no-op."""

    async def remove(self, item_id: str) -> None: ...

    def path_for(self, item_id: str) -> Path: ...
