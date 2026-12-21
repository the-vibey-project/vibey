# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from uuid import UUID

from vibey.domain.engine.models.dependents_still_bumped import DependentsStillBumped
from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.models.unbump_plan import UnbumpPlan
from vibey.domain.engine.services._snapshot_planner import _SnapshotPlanner
from vibey.domain.engine.services.interfaces.unbump_planner_interface import UnbumpPlannerInterface


class UnbumpPlanner(_SnapshotPlanner, UnbumpPlannerInterface):
    """Removes a job from the named set, and re-derives the lane (contract item 6).

    The lane is exactly the named jobs plus all their unfinished transitive dependencies.
    Un-bumping a job is refused, naming them, while another named job depends on it. It
    otherwise clears the job and every pulled job the remaining named jobs no longer need
    -- wherever it was pulled from -- so the lane afterwards is the derivation, with no
    orphan left over. `jobs` is the target and every unfinished job of its project.
    """

    def plan(self, target: UUID, jobs: Mapping[UUID, QueuedJob]) -> UnbumpPlan:
        root = self._target(jobs, target)
        named = self._alive_named(jobs)
        orphans = self._orphans(jobs, named) - {target}
        if not root.bumped:
            swept, skipped = self._clearable(jobs, orphans)
            return UnbumpPlan(target=target, moved=(), swept=swept, skipped=skipped)
        remaining = named - {target}
        # A named job needing it keeps it; so does a lane member this vibey cannot write,
        # which no request can clear and which would otherwise wait behind it.
        dependents = sorted(
            job_id
            for job_id in (remaining | self._stuck(jobs)) - {target}
            if target in self._lane_of(jobs, {job_id})
        )
        if dependents:
            raise DependentsStillBumped(target, tuple(dependents))
        released = self._orphans(jobs, remaining) - orphans - {target}
        clear, left = self._clearable(jobs, orphans | released)
        return UnbumpPlan(
            target=target,
            moved=(target, *(job_id for job_id in clear if job_id in released)),
            swept=tuple(job_id for job_id in clear if job_id in orphans),
            skipped=left,
        )
