# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresRotationCursorRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.rotation_cursor import RotationCursor
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class PostgresRotationCursorRepositoryInterface(Protocol):
    async def get(self, project_id: UUID, engine_id: EngineId) -> RotationCursor | None:
        """Get cursor for one engine, or None if not initialized."""
        ...

    async def list_for_project(self, project_id: UUID) -> tuple[RotationCursor, ...]:
        """Get all cursors for a project, including any a newer vibey keeps for an engine this one does not know."""
        ...

    async def upsert(self, cursor: RotationCursor) -> RotationCursor:
        """Insert or update a cursor."""
        ...

    async def update_many(
        self, project_id: UUID, cursors: tuple[RotationCursor, ...]
    ) -> tuple[RotationCursor, ...]:
        """Update multiple cursors atomically (used after SWRR selection)."""
        ...

    async def initialize_for_project(
        self, project_id: UUID, engines: tuple[EngineId, ...]
    ) -> tuple[RotationCursor, ...]:
        """Initialize cursors for all engines in a project."""
        ...
