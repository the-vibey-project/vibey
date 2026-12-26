# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job queue's statements as SQLAlchemy Core: one definition for every queue writer.

Nothing here executes anything. Every value is a bound parameter, so nothing is ever
formatted into SQL text.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import Select, func, literal, select
from sqlalchemy.dialects.postgresql import Insert, insert
from sqlalchemy.sql.dml import ReturningInsert

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.interfaces.job_statements_interface import (
    JobStatementsInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class JobStatements(JobStatementsInterface):
    """Holds only the two mapped tables, so one is built wherever it is needed."""

    # A job in one of these states will never run again.
    SETTLED = (JobState.SUCCEEDED.value, JobState.FAILED.value, JobState.CANCELLED.value)

    def __init__(self) -> None:
        tables = OrmTables()
        self._jobs = tables.table("job")
        self._dependencies = tables.table("job_dependency")

    def insert_job(self, request: EnqueueRequest) -> ReturningInsert[Any]:
        jobs = self._jobs
        return (
            insert(jobs)
            .values(
                project_id=request.project_id,
                cycle=request.cycle,
                phase=request.phase.value,
                kind=request.kind,
                work_item_id=request.work_item_id,
                payload=dict(request.payload),
                requirement=dict(request.requirement),
                idempotency_key=request.idempotency_key,
                max_attempts=request.max_attempts,
                run_after=func.coalesce(
                    literal(request.run_after, jobs.c["run_after"].type), func.now()
                ),
            )
            .on_conflict_do_nothing(
                index_elements=[jobs.c["project_id"], jobs.c["idempotency_key"]]
            )
            .returning(*jobs.c)
        )

    def insert_dependency(self, job_id: UUID, depends_on: UUID) -> Insert:
        return (
            insert(self._dependencies)
            .values(job_id=job_id, depends_on_job_id=depends_on)
            .on_conflict_do_nothing()
        )

    def notify_ready(self, project_id: UUID) -> Select[Any]:
        return select(func.pg_notify("vibey_job_ready", str(project_id)))

    def by_key(self, project_id: UUID, key: str) -> Select[Any]:
        jobs = self._jobs
        return select(jobs).where(
            jobs.c["project_id"] == project_id, jobs.c["idempotency_key"] == key
        )

    def id_by_key(self, project_id: UUID, key: str) -> Select[Any]:
        return self.by_key(project_id, key).with_only_columns(self._jobs.c["id"])

    def list_for_cycle(self, project_id: UUID, *, cycle: int, kind: str) -> Select[Any]:
        jobs = self._jobs
        return (
            select(jobs)
            .where(
                jobs.c["project_id"] == project_id,
                jobs.c["cycle"] == cycle,
                jobs.c["kind"] == kind,
            )
            .order_by(jobs.c["created_at"].asc(), jobs.c["id"].asc())
        )

    def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None
    ) -> Select[Any]:
        jobs = self._jobs
        statement = (
            select(func.count())
            .select_from(jobs)
            .where(
                jobs.c["project_id"] == project_id,
                jobs.c["cycle"] == cycle,
                jobs.c["phase"] == phase.value,
                jobs.c["state"].not_in(self.SETTLED),
            )
        )
        if exclude is None:
            return statement
        return statement.where(jobs.c["id"] != exclude)

    def depth(self, project_id: UUID) -> Select[Any]:
        jobs = self._jobs
        return (
            select(jobs.c["state"], func.count().label("count"))
            .where(jobs.c["project_id"] == project_id)
            .group_by(jobs.c["state"])
        )

    def get(self, job_id: UUID) -> Select[Any]:
        return select(self._jobs).where(self._jobs.c["id"] == job_id)
