# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.rotation_cursor import RotationCursor
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class RotationCursorRepositoryInterface(Protocol):
    async def get(self, project_id: UUID, engine_id: EngineId) -> RotationCursor | None: ...

    async def list_for_project(self, project_id: UUID) -> tuple[RotationCursor, ...]: ...

    async def upsert(self, cursor: RotationCursor) -> RotationCursor: ...

    async def update_many(
        self, project_id: UUID, cursors: tuple[RotationCursor, ...]
    ) -> tuple[RotationCursor, ...]: ...

    async def initialize_for_project(
        self, project_id: UUID, engines: tuple[EngineId, ...]
    ) -> tuple[RotationCursor, ...]: ...
