# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresQueueReapStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.queue_depth import QueueDepth
    from vibey.domain.engine.services.interfaces.dead_letter_interface import DeadLetterInterface
    from vibey.domain.engine.services.interfaces.reap_verdict_interface import ReapVerdictInterface


@runtime_checkable
class PostgresQueueReapStoreInterface(Protocol):
    async def preview_leases(self) -> tuple[ReapVerdictInterface, ...]: ...

    async def reap_leases(self) -> tuple[ReapVerdictInterface, ...]: ...

    async def ready_depths(self) -> tuple[tuple[UUID, QueueDepth], ...]: ...

    async def parked_count(self, queue: str) -> int: ...

    async def park_dead_letter(
        self,
        project_id: UUID,
        item: DeadLetterInterface,
        verdict: ReapVerdictInterface,
        *,
        origin_owned: bool,
    ) -> UUID | None: ...

    async def record_sighting(self, project_id: UUID, verdict: ReapVerdictInterface) -> bool: ...

    async def open_sightings(self) -> tuple[tuple[UUID, ReapVerdictInterface], ...]: ...

    async def record_cleared(self, project_id: UUID, verdict: ReapVerdictInterface) -> bool: ...
