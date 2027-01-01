# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.services.job import StoredJobState


@dataclass(frozen=True, slots=True)
class QueuedJob:
    """The part of a job row that decides its place in the queue."""

    id: UUID
    state: StoredJobState
    priority: int
    run_after: datetime
    bump_seq: int | None = None
    depends_on: tuple[UUID, ...] = ()
    bump_named: bool = False
    """Bumped by name and not since un-bumped; false for a job pulled into the lane."""
    phase_known: bool = True
    """False for a phase a newer vibey wrote; such a job is never written (vibey#287)."""
    kind: str = ""

    @property
    def bumped(self) -> bool:
        return self.bump_seq is not None

    @property
    def movable(self) -> bool:
        from vibey.domain.engine.services.queue_priority import QueuePriority

        return self.state in QueuePriority.MOVABLE_STATES

    @property
    def named(self) -> bool:
        """In the named set: bumped by name, rather than pulled in for another job."""
        return self.bumped and self.bump_named
