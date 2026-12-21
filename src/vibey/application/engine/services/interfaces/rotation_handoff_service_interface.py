# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RotationHandoffService` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.models.handoff_decision import HandoffDecision
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.handoff_brief import HandoffBrief
    from vibey.domain.engine.models.job_requirement import JobRequirement


@runtime_checkable
class RotationHandoffServiceInterface(Protocol):
    async def handle_wind_down(
        self,
        project_id: UUID,
        work_item_id: str,
        current_engine: EngineId,
        requirement: JobRequirement,
        wind_down_count: int,
        ledger_snapshot: dict[str, object],
        brief: HandoffBrief | None = ...,
    ) -> HandoffDecision:
        """Handle wind-down (exit code 75): select next engine, build brief."""
        ...

    async def handle_capacity_rejection(
        self,
        project_id: UUID,
        current_engine: EngineId,
        capacity_state: Any,
        requirement: JobRequirement,
        ledger_snapshot: dict[str, object],
    ) -> HandoffDecision:
        """Handle capacity rejection: select next engine excluding the one that failed."""
        ...
