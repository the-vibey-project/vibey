# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresStateStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.snapshot_diff_interface import (
        SnapshotDiffInterface,
    )
    from vibey.domain.engine.services.interfaces.snapshot_interface import SnapshotInterface


@runtime_checkable
class PostgresStateStoreInterface(Protocol):
    @staticmethod
    def quote(name: str) -> str:
        """A SQL identifier, quoted. Module-level: shared by the store's every statement and its tests, with no state of its own."""
        ...

    async def snapshot(self) -> SnapshotInterface: ...

    async def apply(self, diff: SnapshotDiffInterface) -> None: ...

    async def base(self, remote: str) -> str | None: ...

    async def set_base(self, remote: str, commit: str | None) -> None: ...

    async def is_empty(self) -> bool: ...
