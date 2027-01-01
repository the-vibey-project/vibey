# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import timedelta

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.build_dependency_wait_interface import (
    BuildDependencyWaitInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.domain.engine.models.job_state import JobState


class BuildDependencyWait(BuildDependencyWaitInterface):
    """An item that builds on another waits for that item to be integrated.

    The wait is decided before an engine is chosen. A dependent that only defers must not be
    counted as an engine selection (each poll would otherwise add one to the rotation's
    bookkeeping, with no session behind it)."""

    DEFAULT_DEPENDENCY_WAIT = timedelta(seconds=30)

    @staticmethod
    async def unintegrated_dependencies(
        jobs: JobRepositoryInterface, job: JobRecord
    ) -> tuple[str, ...]:
        """The items this one builds on that no succeeded `build.integrate` job covers yet."""
        raw = job.payload.get("depends_on_items")
        if not isinstance(raw, list | tuple) or not raw:
            return ()
        integrated = {
            record.work_item_id
            for record in await jobs.list_for_cycle(
                job.project_id, cycle=job.cycle, kind="build.integrate"
            )
            if record.state == JobState.SUCCEEDED
        }
        return tuple(str(dep) for dep in raw if str(dep) not in integrated)
