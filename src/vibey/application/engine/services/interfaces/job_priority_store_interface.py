# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Queue priority's seams (ADR-0054): the store that reorders the queue atomically with
the ledger, where the grant comes from, who is asking, and the one service every
entry point reorders through.

Mirrors `vibey/application/queue_priority.py` (ADR-0016). Interfaces declare; they
never consume.
"""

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
class JobPriorityStoreInterface(Protocol):
    """Reorders one project's queue. Each change locks the rows it reads, applies the
    plan, and appends its ledger event -- moved something or moved nothing -- in ONE
    transaction: a crash leaves the queue and its history as they were. Reached only
    through `QueuePriorityServiceInterface`, which decides whether it may be."""

    async def bump(
        self, job_id: UUID, *, context: PriorityContext, at: datetime, action: PriorityAction = ...
    ) -> PriorityChange:
        """Moves the job, and its unfinished dependencies ahead of it, to the back of the
        bumped jobs. Never touches a lease. Raises a `ReorderRefused` -- unknown job, not
        movable, a dependency that can never finish, a ring, a lock conflict -- changing
        and recording nothing; the caller records the refusal."""
        ...

    async def unbump(
        self, job_id: UUID, *, context: PriorityContext, at: datetime
    ) -> PriorityChange:
        """Takes the job out of the named set and re-derives the lane, clearing every
        pulled job the remaining named jobs no longer need. Raises `DependentsStillBumped`
        while another named job depends on it, and the other `ReorderRefused`s as `bump`
        does."""
        ...

    async def refuse(self, refusal: PriorityRefusal, *, at: datetime) -> None:
        """Records a refused request on the ledger. Changes no job."""
        ...

    async def queue(self, project_id: UUID) -> tuple[QueueEntry, ...]:
        """Every unfinished job of the project: running first, then waiting work in the
        order the claim would take it."""
        ...
