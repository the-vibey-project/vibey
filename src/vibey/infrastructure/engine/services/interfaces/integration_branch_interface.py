# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `IntegrationBranch` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.models.merge_outcome import MergeOutcome


@runtime_checkable
class IntegrationBranchInterface(Protocol):
    async def ensure(self, *, base_ref: str = ...) -> Path: ...

    async def merge_item(self, item_id: str) -> MergeOutcome: ...

    async def undo_merge(self, item_id: str) -> bool: ...

    async def changes(self) -> frozenset[str]: ...

    async def absorb(self, item_id: str, before: frozenset[str]) -> None: ...
