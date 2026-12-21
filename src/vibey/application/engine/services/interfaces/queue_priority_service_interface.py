# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.contracts.queue_entry import QueueEntry
    from vibey.domain.engine.models.priority_change import PriorityChange


@runtime_checkable
class QueuePriorityServiceInterface(Protocol):
    """The only way to reorder the queue: authorises every request (12.j) before it
    looks at the job, records every request, and has the store make the change."""

    async def bump(
        self, project_id: UUID, job_id: UUID, *, source: str | None = ...
    ) -> PriorityChange:
        """Raises a `ReorderRefused` -- `PriorityRefused` for a request with no grant --
        after recording it."""
        ...

    async def unbump(
        self, project_id: UUID, job_id: UUID, *, source: str | None = ...
    ) -> PriorityChange: ...

    async def enqueue(
        self, request: EnqueueRequest, *, source: str | None = ...
    ) -> tuple[JobRecord, PriorityChange]:
        """Enqueues a job already bumped. Refused, nothing is enqueued. A job that has
        already finished is a recorded no-op."""
        ...

    async def queue(self, project_id: UUID) -> tuple[QueueEntry, ...]: ...
