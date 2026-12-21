# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.dispatch_load import DispatchLoad
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.slot_hold import SlotHold


@runtime_checkable
class EngineDispatchServiceInterface(Protocol):
    async def policy(self, project_id: UUID) -> Any:
        """The resolved policy: declared, or measured for `auto` (singleton on any
        missing, invalid or failed measurement)."""
        ...

    async def load(self, job: JobRecord) -> DispatchLoad: ...

    async def hold(self, job: JobRecord, hold: SlotHold, policy: Any) -> datetime:
        """Record the hold and return when the job may be looked at again."""
        ...

    async def reserve_overflow(
        self, job: JobRecord, engine_id: EngineId, grounds: Any, policy: Any
    ) -> bool: ...
