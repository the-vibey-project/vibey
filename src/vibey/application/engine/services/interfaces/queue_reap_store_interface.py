# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.queue_depth import QueueDepth


@runtime_checkable
class QueueReapStoreInterface(Protocol):
    """The PostgreSQL side of reaping: the job queue's leases, its ready work, and the
    parked jobs dead letters become. Every write is one transaction with its ledger
    event, so a reap and its record never part."""

    async def preview_leases(self) -> tuple[Any, ...]:
        """Every expired lease, judged, with nothing written: a dry run."""
        ...

    async def reap_leases(self) -> tuple[Any, ...]:
        """Every expired lease, judged and acted on: requeued while attempts remain,
        parked with a `delivery_exhausted` gate once they are spent. Each verdict returned
        was written and recorded in the same transaction."""
        ...

    async def ready_depths(self) -> tuple[tuple[UUID, QueueDepth], ...]:
        """Every project's job queue, for (d) -- a project with no worker included -- as
        (project, depth): how much work is claimable and unclaimed, and how long the oldest
        of it has been claimable. A project with nothing claimable is left out."""
        ...

    async def parked_count(self, queue: str) -> int:
        """How many dead letters from `queue` are parked already, in any project."""
        ...

    async def park_dead_letter(
        self, project_id: UUID, item: Any, verdict: Any, *, origin_owned: bool
    ) -> UUID | None:
        """Park one dead letter as a job with a `human_gate` row, and record the verdict,
        in one transaction. The job id, or None when this identity is parked already -- in
        any project: one dead letter is one decision (finding 9). `origin_owned` says
        whether the queue its headers name is vibey's: only then is replay offered."""
        ...

    async def record_sighting(self, project_id: UUID, verdict: Any) -> bool:
        """Record a surfaced condition unless the ledger already holds this sighting open,
        whoever recorded it. True when this call recorded it."""
        ...

    async def open_sightings(self) -> tuple[tuple[UUID, Any], ...]:
        """Every sighting whose latest record is still `surface`, with the project it was
        recorded under."""
        ...

    async def record_cleared(self, project_id: UUID, verdict: Any) -> bool:
        """Close an open sighting, unless another process closed it first. True when this
        call closed it."""
        ...
