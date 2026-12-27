# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The dispatch lifecycle's statements (ADR-0044 §4), as SQLAlchemy Core.

Nothing here executes anything, and every value is a bound parameter.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Interval, Select, Update, and_, exists, func, literal, or_, select, update
from sqlalchemy.sql.dml import ReturningUpdate

from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.engine.repositories.interfaces.dispatch_statements_interface import (
    DispatchStatementsInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.job_statements_interface import (
    JobStatementsInterface,
)
from vibey.infrastructure.engine.repositories.job_statements import JobStatements
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class DispatchStatements(DispatchStatementsInterface):
    """A job's dispatches: released when it becomes claimable, claimed by generation."""

    def __init__(self, *, jobs: JobStatementsInterface | None = None) -> None:
        tables = OrmTables()
        self._job = tables.table("job")
        self._dependencies = tables.table("job_dependency")
        self._statements = JobStatements() if jobs is None else jobs

    def release_enqueued(self, job_id: UUID) -> ReturningUpdate[Any]:
        return self._release(self._job.c["id"] == job_id)

    def release_dependents(self, acked_job_id: UUID) -> ReturningUpdate[Any]:
        dependencies = self._dependencies
        return self._release(
            exists().where(
                dependencies.c["job_id"] == self._job.c["id"],
                dependencies.c["depends_on_job_id"] == acked_job_id,
            )
        )

    def claim_dispatched(
        self, dispatch: JobDispatch, *, owner: str, lease: timedelta
    ) -> ReturningUpdate[Any]:
        """Lease the one row a delivery names, at its generation, or nothing. An expired
        lease is taken over."""
        job = self._job
        return (
            update(job)
            .where(
                job.c["id"] == dispatch.job_id,
                job.c["project_id"] == dispatch.project_id,
                job.c["dispatch_seq"] == dispatch.dispatch_seq,
                or_(
                    job.c["state"] == JobState.READY.value,
                    and_(
                        job.c["state"] == JobState.LEASED.value,
                        job.c["lease_expires_at"] < func.now(),
                    ),
                ),
                job.c["run_after"] <= func.now(),
                ~self._statements.deps_unmet(job),
            )
            .values(
                state=JobState.LEASED.value,
                lease_owner=owner,
                lease_expires_at=func.now() + literal(lease, Interval()),
                attempts=job.c["attempts"] + 1,
                updated_at=func.now(),
            )
            .returning(*job.c)
        )

    def snapshot(self, job_id: UUID) -> Select[Any]:
        """What a missed claim looked at, for `DispatchMissPolicy`."""
        job = self._job
        return select(
            job.c["state"],
            job.c["dispatch_seq"],
            job.c["run_after"],
            job.c["lease_expires_at"],
            (~self._statements.deps_unmet(job)).label("deps_met"),
        ).where(job.c["id"] == job_id)

    def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> Update:
        """Stamp the published generation only, so a stale relay never marks a newer one."""
        job = self._job
        return (
            update(job)
            .where(job.c["id"] == job_id, job.c["dispatch_seq"] == dispatch_seq)
            .values(dispatched_at=func.now())
        )

    def _release(self, which: Any) -> ReturningUpdate[Any]:
        """Generation 0 to 1, for a ready row that waits on nothing. A row already
        dispatched has a generation and is left alone, so a replay writes nothing."""
        job = self._job
        return (
            update(job)
            .where(
                which,
                job.c["state"] == JobState.READY.value,
                job.c["dispatch_seq"] == 0,
                ~self._statements.deps_unmet(job),
            )
            .values(dispatch_seq=1, dispatched_at=None)
            .returning(
                job.c["id"],
                job.c["project_id"],
                job.c["dispatch_seq"],
                job.c["kind"],
                job.c["run_after"],
            )
        )
