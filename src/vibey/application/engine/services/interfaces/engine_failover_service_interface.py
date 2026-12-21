# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_failover_decision import EngineFailoverDecision
    from vibey.application.engine.services.interfaces.brief_producer_interface import (
        BriefProducerInterface,
    )
    from vibey.domain.engine.models.engine_capacity import EngineCapacity
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.job_requirement import JobRequirement


@runtime_checkable
class EngineFailoverServiceInterface(Protocol):
    async def status(self, project_id: UUID) -> Any: ...

    async def fail_over(
        self,
        project_id: UUID,
        *,
        from_engine: EngineId,
        capacity: EngineCapacity.CapacityState,
        requirement: JobRequirement,
        producer: BriefProducerInterface,
        ref: Any,
        budget: Any,
    ) -> EngineFailoverDecision: ...

    async def record_probe(
        self, project_id: UUID, *, engine: EngineId, ok: bool, detail: str = ...
    ) -> Any: ...

    async def hand_back(
        self, project_id: UUID, *, producer: BriefProducerInterface, ref: Any, budget: Any
    ) -> EngineFailoverDecision: ...
