# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.project_lookup_interface import (
    ProjectLookupInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.contracts.project_record import ProjectRecord


@runtime_checkable
class ProjectReaderInterface(ProjectLookupInterface, Protocol):
    """Reads projects and changes nothing: one, the latest, or every one."""

    async def get_latest(self) -> ProjectRecord | None: ...

    async def list_all(self) -> tuple[ProjectRecord, ...]:
        """Every project, newest first: `created_at` descending, then id."""
        ...
