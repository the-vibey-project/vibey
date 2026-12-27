# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Enqueues `ledger.rotate` for each project that declared `[ledger] standard_n` (vibey#114).

Runs from the worker's idle loop, at most once per interval per scope. One window per
project per sweep, the one after the last sealed seq, so a long ledger is worked through
without flooding the queue. The job carries cycle 0: it belongs to no delivery cycle, so it
never holds back a phase guard, and a window has one key for the life of the project.
"""

from __future__ import annotations

from datetime import datetime
from typing import ClassVar
from uuid import UUID

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.application.engine.services.interfaces.ledger_rotation_record_interface import (
    LedgerRotationRecordInterface,
)
from vibey.application.engine.services.interfaces.ledger_rotation_sweep_interface import (
    LedgerRotationSweepInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.application.engine.services.interfaces.project_reader_interface import (
    ProjectReaderInterface,
)
from vibey.domain.engine.models.ledger_window import LedgerWindow
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.ledger_rotation_policy import LedgerRotationPolicy


class LedgerRotationSweep(LedgerRotationSweepInterface):
    KIND: ClassVar[str] = "ledger.rotate"

    def __init__(
        self,
        *,
        projects: ProjectReaderInterface,
        record: LedgerRotationRecordInterface,
        jobs: JobRepositoryInterface,
        clock: ClockInterface,
        logger: LoggerInterface,
        interval_seconds: int,
    ) -> None:
        self._projects = projects
        self._record = record
        self._jobs = jobs
        self._clock = clock
        self._log = logger
        self._interval = interval_seconds
        self._last: dict[UUID | None, datetime] = {}

    async def run_if_due(self, project_id: UUID | None) -> tuple[LedgerWindow, ...] | None:
        now = self._clock.now()
        last = self._last.get(project_id)
        if last is not None and (now - last).total_seconds() < self._interval:
            return None
        # Claimed before the first await, so parallel drive loops cannot both find it due.
        self._last[project_id] = now
        return await self.run(project_id)

    async def run(self, project_id: UUID | None = None) -> tuple[LedgerWindow, ...]:
        """The windows newly enqueued. One project's failure is reported, never another's."""
        if project_id is None:
            projects = await self._projects.list_all()
        else:
            found = await self._projects.get(project_id)
            projects = (found,) if found is not None else ()
        enqueued: list[LedgerWindow] = []
        for project in projects:
            try:
                window = await self._enqueue_next(project)
            except Exception as exc:
                self._log.warning(
                    "ledger.rotation_failed", project_id=str(project.project_id), error=str(exc)
                )
                continue
            if window is not None:
                enqueued.append(window)
        return tuple(enqueued)

    async def _enqueue_next(self, project: ProjectRecord) -> LedgerWindow | None:
        policy = LedgerRotationPolicy.from_config(project.config)
        if policy.standard_n is None or not isinstance(project.phase, Phase):
            return None
        pid = project.project_id
        window = policy.next_window(
            latest_seq=await self._record.latest_seq(pid),
            sealed_through=await self._record.sealed_through(pid),
        )
        if window is None:
            return None
        key = Job.idempotency_key(pid, 0, self.KIND, window.subject)
        queued = await self._jobs.list_for_cycle(pid, cycle=0, kind=self.KIND)
        if any(job.idempotency_key == key for job in queued):
            return None
        await self._jobs.enqueue(
            EnqueueRequest(
                project_id=pid,
                cycle=0,
                phase=project.phase,
                kind=self.KIND,
                idempotency_key=key,
                payload={
                    "first_seq": window.first_seq,
                    "last_seq": window.last_seq,
                    "codec": policy.codec,
                },
                requirement={},
                max_attempts=7,
            )
        )
        return window
