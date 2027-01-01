# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.queued_job import QueuedJob


@runtime_checkable
class ClaimOrderInterface(Protocol):
    """The claim query's ORDER BY, as a sort key over a snapshot of the queue."""

    def key(self, job: QueuedJob) -> tuple[bool, int, int, int, datetime, UUID]:
        """Bumped before unbumped, then bump order, priority, run_after and id."""
        ...

    def sort(self, jobs: Iterable[QueuedJob]) -> tuple[QueuedJob, ...]:
        """`jobs` in the order the claim would take them, were all claimable."""
        ...

    def rank(self, kind: str) -> int:
        """0 for a job that finishes a built item, 1 for every other."""
        ...
