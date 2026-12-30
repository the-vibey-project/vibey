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


class DependencyWait(DependencyWaitInterface):
    """Says whether an implement job must wait, and for what."""

    def __init__(
        self,
        *,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        wait: timedelta = BuildDependencyWait.DEFAULT_DEPENDENCY_WAIT,
    ) -> None:
        self._jobs = jobs
        self._clock = clock
        self._wait = wait

    async def deferral(self, job: JobRecord) -> Defer | None:
        """A Defer (not a failure, not an attempt) while a dependency is unintegrated."""
        waiting_for = await BuildDependencyWait.unintegrated_dependencies(self._jobs, job)
        if not waiting_for:
            return None
        return Defer(
            retry_at=self._clock.now() + self._wait,
            detail=(
                f"waiting for {', '.join(waiting_for)} to be integrated, so this item "
                "builds on their code"
            ),
            waiting=True,
        )
