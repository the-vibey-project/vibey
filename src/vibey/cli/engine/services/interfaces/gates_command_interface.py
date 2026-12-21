# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class GatesCommandInterface(Protocol):
    """Runs `vibey gates`: every project's open gates, or one project's."""

    async def run(self, project_id: UUID | None, *, as_json: bool) -> None:
        """Exits 1 when `project_id` names no project, saying so on stderr."""
        ...
