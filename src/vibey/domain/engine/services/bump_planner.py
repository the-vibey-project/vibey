# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from uuid import UUID

from vibey.domain.engine.models.bump_plan import BumpPlan
from vibey.domain.engine.models.dependency_cannot_finish import DependencyCannotFinish
from vibey.domain.engine.models.dependency_cycle import DependencyCycle
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.services._snapshot_planner import _SnapshotPlanner
from vibey.domain.engine.services.interfaces.bump_planner_interface import BumpPlannerInterface


class BumpPlanner(_SnapshotPlanner, BumpPlannerInterface):
    """Moves a job to the front, and its unfinished dependencies ahead of it."""

    def plan(
        self, target: UUID, jobs: Mapping[UUID, QueuedJob], *, finished_ok: bool = False
    ) -> BumpPlan:
        from vibey.domain.engine.services.queue_priority import QueuePriority

        job = self._get(jobs, target)
        orphans = self._orphans(jobs, self._alive_named(jobs))
        if finished_ok and job.state in QueuePriority.FINISHED_STATES:
            swept, skipped = self._clearable(jobs, orphans)
            return BumpPlan(target=target, moved=(), swept=swept, skipped=skipped)
        self._target(jobs, target)
        members = self._needs(jobs, job)
        blockers = sorted(
            {
                dep_id
                for member in members.values()
                for dep_id in member.depends_on
                if not jobs[dep_id].movable and jobs[dep_id].state is not JobState.SUCCEEDED
            }
        )
        if blockers:
            raise DependencyCannotFinish(
                target, tuple((dep_id, jobs[dep_id].state.value) for dep_id in blockers)
            )
        ordered = self._dependencies_first(members)
        moved = tuple(member.id for member in ordered if not member.bumped)
        for moving in moved:
            self._writable(jobs[moving])
        swept, skipped = self._clearable(jobs, orphans - set(members))
        return BumpPlan(
            target=target,
            moved=moved,
            kept=tuple(m.id for m in ordered if m.bumped and m.id != target),
            named=job.bumped and not job.named,
            swept=swept,
            skipped=skipped,
        )

    def _dependencies_first(self, members: Mapping[UUID, QueuedJob]) -> list[QueuedJob]:
        """Every job after the members it depends on; among those free to go next, the
        one the claim would take first, so pulled jobs keep their relative order."""
        pending = {
            job_id: {dep for dep in job.depends_on if dep in members}
            for job_id, job in members.items()
        }
        ordered: list[QueuedJob] = []
        while pending:
            free = [members[job_id] for job_id, deps in pending.items() if not deps]
            if not free:
                raise DependencyCycle(self._ring(pending))
            nxt = min(free, key=self._order.key)
            ordered.append(nxt)
            del pending[nxt.id]
            for deps in pending.values():
                deps.discard(nxt.id)
        return ordered

    @staticmethod
    def _ring(pending: Mapping[UUID, set[UUID]]) -> tuple[UUID, ...]:
        """The jobs on the ring itself: what is left once every job that nothing
        remaining depends on -- the ring's victims downstream -- is peeled away."""
        remaining = {job_id: set(deps) for job_id, deps in pending.items()}
        while True:
            needed = set().union(*remaining.values())
            victims = [job_id for job_id in remaining if job_id not in needed]
            if not victims:
                return tuple(sorted(remaining))
            for job_id in victims:
                del remaining[job_id]
