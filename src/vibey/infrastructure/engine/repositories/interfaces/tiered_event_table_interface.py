# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TieredEventTable` offers: interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class TieredEventTableInterface(Protocol):
    async def events(self, conn: Any, project_id: UUID | None) -> Any:
        """A SQLAlchemy `FromClause` with the `event` table's columns that holds every record
        of `project_id` (every project for None): the raw rows, and each sealed record whose
        raw row is gone. A segment needed for that which will not open raises."""
        ...
