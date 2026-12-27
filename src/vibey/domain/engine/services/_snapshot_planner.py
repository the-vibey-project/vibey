# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable, Mapping
from uuid import UUID

from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.not_reorderable import NotReorderable
from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.services.interfaces.claim_order_interface import ClaimOrderInterface
from vibey.domain.engine.services.interfaces.snapshot_planner_interface import (
    SnapshotPlannerInterface,
)


class _SnapshotPlanner(SnapshotPlannerInterface):
    """Lookups over a locked snapshot, shared by both planners.

    A job the snapshot lacks is a caller bug: the store fetches what it hands in, so a
    gap means it fetched the wrong rows, and guessing at the missing job's state would
    be worse than stopping. Private, with no public surface: each planner's interface is
    its whole contract.
    """

    def __init__(self, order: ClaimOrderInterface | None = None) -> None:
        from vibey.domain.engine.services.queue_priority import QueuePriority

        if order is None:
            order = QueuePriority.claim_order()
        self._order = order

    @staticmethod
    def _get(jobs: Mapping[UUID, QueuedJob], job_id: UUID) -> QueuedJob:
        job = jobs.get(job_id)
        if job is None:
            raise LookupError(f"job {job_id} is not in the snapshot the plan was given")
        return job

    @staticmethod
    def _writable(job: QueuedJob) -> None:
        if not job.phase_known:
            raise NotReorderable(job.id, "its phase is one this vibey does not know")

    def _target(self, jobs: Mapping[UUID, QueuedJob], job_id: UUID) -> QueuedJob:
        job = self._get(jobs, job_id)
        if not job.movable:
            raise NotReorderable(
                job_id, f"it is {job.state.value}, and only an unfinished job can be moved"
            )
        self._writable(job)
        return job

    @staticmethod
    def _alive_named(jobs: Mapping[UUID, QueuedJob]) -> set[UUID]:
        """The named set that still counts: named jobs that have not finished. A named
        job in a state this vibey does not know is kept, not guessed finished."""
        from vibey.domain.engine.services.queue_priority import QueuePriority

        return {
            j.id for j in jobs.values() if j.named and j.state not in QueuePriority.FINISHED_STATES
        }

    @staticmethod
    def _cannot_write(job: QueuedJob) -> bool:
        """A row a newer vibey wrote: a phase or a state this one has no member for."""
        return not job.phase_known or not isinstance(job.state, JobState)

    def _lane_of(self, jobs: Mapping[UUID, QueuedJob], roots: Iterable[UUID]) -> set[UUID]:
        """`roots` and every job they depend on, transitively, through every unfinished
        link -- one in a state this vibey does not know included, since it is not finished.
        This is the lane's derivation; what a bump may move is `_needs`, which stops there."""
        from vibey.domain.engine.services.queue_priority import QueuePriority

        reached: set[UUID] = set()
        stack = list(roots)
        while stack:
            job_id = stack.pop()
            if job_id in reached:
                continue
            reached.add(job_id)
            for dep_id in self._get(jobs, job_id).depends_on:
                if self._get(jobs, dep_id).state not in QueuePriority.FINISHED_STATES:
                    stack.append(dep_id)
        return reached

    def _orphans(self, jobs: Mapping[UUID, QueuedJob], named: set[UUID]) -> set[UUID]:
        """Unfinished lane members the lane, derived from `named`, does not contain."""
        from vibey.domain.engine.services.queue_priority import QueuePriority

        derived = self._lane_of(jobs, named)
        return {
            j.id
            for j in jobs.values()
            if j.bumped and j.state not in QueuePriority.FINISHED_STATES and j.id not in derived
        }

    def _stuck(self, jobs: Mapping[UUID, QueuedJob]) -> set[UUID]:
        """Lane members this vibey cannot write."""
        from vibey.domain.engine.services.queue_priority import QueuePriority

        return {
            j.id
            for j in jobs.values()
            if j.bumped and j.state not in QueuePriority.FINISHED_STATES and self._cannot_write(j)
        }

    def _clearable(
        self, jobs: Mapping[UUID, QueuedJob], ids: set[UUID]
    ) -> tuple[tuple[UUID, ...], tuple[UUID, ...]]:
        """`ids` in claim order, split into those it may clear and those it leaves alone
        rather than refuse the request: a job this vibey cannot write, and every job such
        a job still needs -- clearing those would leave it ahead of work it waits on."""
        left = self._lane_of(jobs, {i for i in ids if self._cannot_write(jobs[i])}) & ids
        ordered = self._order.sort(jobs[job_id] for job_id in ids)
        return (
            tuple(j.id for j in ordered if j.id not in left),
            tuple(j.id for j in ordered if j.id in left),
        )

    def _needs(self, jobs: Mapping[UUID, QueuedJob], root: QueuedJob) -> dict[UUID, QueuedJob]:
        """`root` and every unfinished job it depends on, transitively."""
        reached: dict[UUID, QueuedJob] = {}
        stack = [root]
        while stack:
            job = stack.pop()
            if job.id in reached:
                continue
            reached[job.id] = job
            for dep_id in job.depends_on:
                dep = self._get(jobs, dep_id)
                if dep.movable:
                    stack.append(dep)
        return reached
