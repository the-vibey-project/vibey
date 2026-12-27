# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.services.interfaces.job_handler_interface import (
        JobHandlerInterface,
    )


@runtime_checkable
class JobHandlerFactoryInterface(Protocol):
    """Builds a handler per claimed job, for kinds whose collaborators are
    job-scoped: BUILD handlers need worktree/integration managers bound to
    `job.cycle` and (later) an engine selected per attempt, so a single
    handler instance constructed at worker start cannot serve them."""

    async def create(self, job: JobRecord) -> JobHandlerInterface: ...
