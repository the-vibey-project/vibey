# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import timedelta

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.services.build_dependency_wait import BuildDependencyWait
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.dependency_wait_interface import (
    DependencyWaitInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.domain.engine.models.job_state import JobState


class DependencyWait(DependencyWaitInterface):
    """Says whether an implement job must wait, and for what."""

    def __init__(
        self,
        *,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        wait: timedelta = BuildDependencyWait.DEFAULT_DEPENDENCY_WAIT,
        gated_wait: timedelta = timedelta(minutes=2),
    ) -> None:
        self._gated_wait = gated_wait
        self._jobs = jobs
        self._clock = clock
        self._wait = wait

    async def deferral(self, job: JobRecord) -> Defer | None:
        """A Defer (not a failure, not an attempt) while a dependency is unintegrated."""
        waiting_for = await BuildDependencyWait.unintegrated_dependencies(self._jobs, job)
        if not waiting_for:
            return None
        # Behind an open gate nothing moves until a person answers, and every claim
        # writes two ledger events.
        wait = self._gated_wait if await self._gated(job, waiting_for) else self._wait
        return Defer(
            retry_at=self._clock.now() + wait,
            detail=(
                f"waiting for {', '.join(waiting_for)} to be integrated, so this item "
                "builds on their code"
            ),
            waiting=True,
        )

    async def _gated(self, job: JobRecord, waiting_for: tuple[str, ...]) -> bool:
        """Whether an item in the way, however far back, is parked for a person."""
        jobs = [
            record
            for kind in ("build.implement", "build.verify", "build.integrate")
            for record in await self._jobs.list_for_cycle(
                job.project_id, cycle=job.cycle, kind=kind
            )
        ]
        parked = {j.work_item_id for j in jobs if j.state == JobState.AWAITING_HUMAN}
        behind: dict[str | None, object] = {
            j.work_item_id: j.payload.get("depends_on_items")
            for j in jobs
            if j.kind == "build.implement"
        }
        seen: set[str] = set()
        todo = list(waiting_for)
        while todo:
            item = todo.pop()
            if item in parked:
                return True
            if item not in seen:
                seen.add(item)
                earlier = behind.get(item)
                if isinstance(earlier, list | tuple):
                    todo.extend(str(each) for each in earlier)
        return False
