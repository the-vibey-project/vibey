# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `FileMediaPromptStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class FileMediaPromptStoreInterface(Protocol):
    async def load(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int
    ) -> str | None: ...

    async def save(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int, prompt: str
    ) -> str: ...
