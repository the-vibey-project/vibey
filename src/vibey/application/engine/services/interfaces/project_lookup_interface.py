# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord


@runtime_checkable
class ProjectLookupInterface(Protocol):
    """Reads one project as it is now. What the budget brake reads a project's caps
    through, at every BUILD session."""

    async def get(self, project_id: UUID) -> ProjectRecord | None: ...
