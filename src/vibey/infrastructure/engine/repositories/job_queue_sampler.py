# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job queue, measured (8.g, #658): depth, age and wait per backlog state, and the rate
jobs settle at. A source the worker's ticker collects on the `[measure]` period.

Under either queue backend the job rows stay in PostgreSQL, so this reports the job queue
under both; a broker's own depth is not read here."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Final
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.sql import Select

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.repositories.interfaces.job_queue_sampler_interface import (
    JobQueueSamplerInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class JobQueueSampler(JobQueueSamplerInterface):
    """Reads through the ORM seam, across every project: the queue is one queue."""

    BACKLOG_STATES: Final = (
        JobState.READY,
        JobState.LEASED,
        JobState.AWAITING_HUMAN,
        JobState.AWAITING_CAPACITY,
    )
    SETTLED_STATES: Final = (JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED)

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        clock: ClockInterface,
        states: tuple[JobState, ...] = BACKLOG_STATES,
        ids: Callable[[], UUID] = uuid4,
    ) -> None:
        self._orm = orm
        self._clock = clock
        self._states = states
        self._ids = ids
        self._jobs = OrmTables().table("job")
        self._previous: datetime | None = None

    @property
    def name(self) -> str:
        return "postgres.job"

    async def collect(self) -> tuple[Measurement, ...]:
        """Every configured state, zero-filled: a drained queue records depth 0, not silence."""
        now = self._clock.now()
        previous = self._previous
        async with self._orm.connect() as conn:
            rows = (await conn.execute(self._backlog(now))).mappings().all()
            settled = None if previous is None else await conn.scalar(self._settled(previous, now))
        by_state = {Job.JOB_STATE_PARSER.parse(str(row["state"])): row for row in rows}
        found = [self._state(state, by_state.get(state), now) for state in self._states]
        if previous is not None and (seconds := (now - previous).total_seconds()) > 0:
            count = int(settled or 0)
            found.append(
                self._measurement(
                    "postgres.job.settled",
                    (
                        Reading(Metric.COUNT, count),
                        Reading(Metric.THROUGHPUT_PER_SECOND, count / seconds),
                    ),
                    previous,
                    now,
                )
            )
        # Only after a successful collect, so a failed one leaves no hole in the window.
        self._previous = now
        return tuple(found)

    def _backlog(self, now: datetime) -> Select[tuple[object, ...]]:
        jobs = self._jobs.c
        return (
            select(
                jobs["state"],
                func.count().label("depth"),
                func.min(jobs["created_at"]).label("oldest"),
                func.min(jobs["run_after"]).filter(jobs["run_after"] <= now).label("due"),
            )
            .where(jobs["state"].in_([state.value for state in self._states]))
            .group_by(jobs["state"])
        )

    def _settled(self, previous: datetime, now: datetime) -> Select[tuple[int]]:
        jobs = self._jobs.c
        return select(func.count()).where(
            jobs["state"].in_([state.value for state in self.SETTLED_STATES]),
            jobs["updated_at"] > previous,
            jobs["updated_at"] <= now,
        )

    def _state(
        self, state: JobState, row: Mapping[str, object] | None, now: datetime
    ) -> Measurement:
        readings = [Reading(Metric.DEPTH, int(str(row["depth"])) if row else 0)]
        if row and isinstance(oldest := row.get("oldest"), datetime):
            age = max(0.0, (now - oldest).total_seconds())
            readings.append(Reading(Metric.OLDEST_AGE_SECONDS, age))
        # Waiting means runnable and not yet claimed, so only `ready` jobs wait.
        if row and state is JobState.READY and isinstance(due := row.get("due"), datetime):
            readings.append(Reading(Metric.WAIT_SECONDS, max(0.0, (now - due).total_seconds())))
        return self._measurement(f"postgres.job.{state.value}", tuple(readings), now, now)

    def _measurement(
        self,
        name: str,
        readings: tuple[Reading, ...],
        started_at: datetime,
        ended_at: datetime,
    ) -> Measurement:
        return Measurement(
            measurement_id=self._ids(),
            subject=MeasuredSubject(SubjectKind.QUEUE, name),
            outcome=MeasuredOutcome.SAMPLED,
            started_at=started_at,
            ended_at=ended_at,
            readings=readings,
        )
