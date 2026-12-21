# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class PreflightHealthServiceInterface(Protocol):
    """The engine-health operations needed by the startup preflight."""

    async def record_preflight(
        self, project_id: UUID, engine_id: EngineId, preflight: PreflightResult
    ) -> EngineHealthRecord: ...

    async def list_for_project(self, project_id: UUID) -> tuple[EngineHealthRecord, ...]: ...
