# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class AbandonCommandInterface(Protocol):
    """Runs `vibey abandon` through the one abandonment service."""

    async def run(
        self, project_id: UUID, *, reason: str, by: str | None, as_json: bool, dry_run: bool
    ) -> None:
        """Exits 2, changing nothing, for a reason or label that cannot be recorded; 1
        for an unknown project; 3 for a project that cannot be abandoned."""
        ...
