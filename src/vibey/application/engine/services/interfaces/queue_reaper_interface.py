# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    pass


@runtime_checkable
class QueueReaperInterface(Protocol):
    """Runs one reaper pass over the job queue and the broker."""

    async def run(self, project_id: UUID, *, dry_run: bool = ..., leases: bool = ...) -> Any:
        """One pass. Ready work and broker verdicts are judged for, and recorded under,
        `project_id`; a lease verdict is recorded under its own job's project. `leases=False`
        skips the lease reap for a caller that has just run it. A dry run judges
        everything and writes nothing -- not even the broker policy."""
        ...

    async def run_if_due(self, project_id: UUID) -> Any | None:
        """A pass without the lease reap, at most once per `[queue.reap] interval_seconds`
        per process; None when it was not due, or reaping is switched off."""
        ...
