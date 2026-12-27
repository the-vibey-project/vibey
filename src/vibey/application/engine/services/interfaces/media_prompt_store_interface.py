# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class MediaPromptStoreInterface(Protocol):
    async def load(self, project_id: UUID, cycle: int, asset_id: str, revision: int) -> str | None:
        """The prompt a revision was (or will be) generated from, once its prompt job ran."""
        ...

    async def save(
        self, project_id: UUID, cycle: int, asset_id: str, revision: int, prompt: str
    ) -> str:
        """Record a revision's prompt and publish it as `prompts/<asset-id>.md`; returns the
        published path. The same prompt again is a no-op, a different one is refused."""
        ...
