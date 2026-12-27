# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LedgerStorageCommand` offers; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class LedgerStorageCommandInterface(Protocol):
    async def tiers(self, project_id: UUID | None, *, as_json: bool) -> None: ...

    async def archive(self, project_id: UUID | None, *, as_json: bool) -> None: ...

    async def verify(self, project_id: UUID | None, *, deep: bool, as_json: bool) -> None: ...

    async def restore(
        self, project_id: UUID, *, out: Path, bucket: str | None, as_json: bool
    ) -> None: ...
