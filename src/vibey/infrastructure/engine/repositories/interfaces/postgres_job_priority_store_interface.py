# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresJobPriorityStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.queue_entry import QueueEntry
    from vibey.domain.engine.models.priority_action import PriorityAction
    from vibey.domain.engine.models.priority_change import PriorityChange
    from vibey.domain.engine.models.priority_context import PriorityContext
    from vibey.domain.engine.models.priority_refusal import PriorityRefusal


@runtime_checkable
class PostgresJobPriorityStoreInterface(Protocol):
    async def bump(
        self, job_id: UUID, *, context: PriorityContext, at: datetime, action: PriorityAction = ...
    ) -> PriorityChange: ...

    async def unbump(
        self, job_id: UUID, *, context: PriorityContext, at: datetime
    ) -> PriorityChange: ...

    async def refuse(self, refusal: PriorityRefusal, *, at: datetime) -> None: ...

    async def queue(self, project_id: UUID) -> tuple[QueueEntry, ...]: ...
