# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresJobRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.job_state import JobState
    from vibey.domain.engine.models.phase import Phase
    from vibey.domain.engine.models.unrecognized_job_state import UnrecognizedJobState


@runtime_checkable
class PostgresJobRepositoryInterface(Protocol):
    async def enqueue(self, request: EnqueueRequest) -> JobRecord: ...

    async def enqueue_batch(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]: ...

    async def list_for_cycle(
        self, project_id: UUID, *, cycle: int, kind: str
    ) -> tuple[JobRecord, ...]: ...

    async def claim(
        self, project_id: UUID, *, owner: str, lease: timedelta
    ) -> JobRecord | None: ...

    async def claimable_projects(self) -> tuple[UUID, ...]: ...

    async def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> bool: ...

    async def ack(self, job_id: UUID, *, owner: str) -> bool: ...

    async def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> bool: ...

    async def park(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object] | None = None
    ) -> bool: ...

    async def grant_attempts(self, job_id: UUID, *, owner: str, max_attempts: int) -> bool: ...

    async def recover_leased(self, project_id: UUID | None) -> int:
        """Every `leased` job, of one project or all, back to `ready`; how many."""
        ...

    async def count_leased(self, project_id: UUID | None) -> int:
        """How many jobs `recover_leased` would put back."""
        ...

    async def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> bool: ...

    async def reap(self) -> int:
        """Every expired lease: requeued while attempts remain, parked with a `delivery_exhausted` gate once they are spent, each with its `QueueReaped` event. The count is of reaps that were written, never of rows that were merely seen."""
        ...

    async def assign_engine(self, job_id: UUID, *, owner: str, engine_id: EngineId) -> bool: ...

    async def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None = ...
    ) -> int: ...

    async def queue_depth(
        self, project_id: UUID
    ) -> Mapping[JobState | UnrecognizedJobState, int]: ...

    async def get(self, job_id: UUID) -> JobRecord | None: ...
