# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether a `build.verify` job still has anything to judge.

A verify that fails its gates defers and stays queued, and the repair it bought queues a
verify of its own. Left alone both run: the second passes and integrates, the worktree is
retired, and the first fails in a directory that is gone. So one verify per item judges at
a time, and none judges while a repair is changing what it would read."""

from __future__ import annotations

from datetime import timedelta

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.verify_standing_interface import (
    VerifyStandingInterface,
)
from vibey.domain.engine.models.job_state import JobState


class VerifyStanding(VerifyStandingInterface):
    _DONE = (JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED)

    def __init__(
        self,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        backoff: timedelta = timedelta(seconds=30),
    ) -> None:
        self._jobs = jobs
        self._clock = clock
        self._backoff = backoff

    async def outcome(self, job: JobRecord) -> Success | Defer | None:
        """None when this job is the one to judge; otherwise what to do instead."""
        for integrate in await self._siblings(job, "build.integrate"):
            # Only one queued after this verify covers it: an ultra pass integrates and
            # then queues a new verify for the next pass.
            if integrate.state == JobState.SUCCEEDED and integrate.created_at > job.created_at:
                return self._superseded(job, "the item is already integrated")
        newer = [
            other
            for other in await self._siblings(job, "build.verify")
            if (other.created_at, str(other.id)) > (job.created_at, str(job.id))
        ]
        if any(other.state == JobState.SUCCEEDED for other in newer):
            return self._superseded(job, "a newer verification passed")
        if any(other.state not in VerifyStanding._DONE for other in newer):
            return self._wait(f"a newer verification of {job.work_item_id!r} is still to run")
        for implement in await self._siblings(job, "build.implement"):
            if implement.payload.get("repair_finding_id") and (
                implement.state not in VerifyStanding._DONE
            ):
                return self._wait(f"a repair of {job.work_item_id!r} is still to finish")
        return None

    async def _siblings(self, job: JobRecord, kind: str) -> tuple[JobRecord, ...]:
        return tuple(
            other
            for other in await self._jobs.list_for_cycle(job.project_id, cycle=job.cycle, kind=kind)
            if other.work_item_id == job.work_item_id and other.id != job.id
        )

    def _superseded(self, job: JobRecord, why: str) -> Success:
        return Success({"work_item_id": job.work_item_id, "superseded": why})

    def _wait(self, why: str) -> Defer:
        return Defer(retry_at=self._clock.now() + self._backoff, detail=why, waiting=True)
