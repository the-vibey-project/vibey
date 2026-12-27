# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The dispatch lifecycle's statements (ADR-0044 §4), as SQLAlchemy Core.

Nothing here executes anything, and every value is a bound parameter.
"""

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Interval,
    Select,
    Update,
    and_,
    case,
    exists,
    func,
    insert,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy.sql.dml import ReturningInsert, ReturningUpdate

from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.job import Job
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
        self._gates = OrmTables().table("human_gate")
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

    def nack_redispatch(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object]
    ) -> ReturningUpdate[Any]:
        """The queue's own nack, with a new generation only when the row goes back to
        `ready`: the `CASE` reads the old attempts, the test the nack's state `CASE` makes."""
        job = self._job
        statement: ReturningUpdate[Any] = (
            self._statements.nack(job_id, owner=owner, error=error)
            .values(
                dispatch_seq=case(
                    (job.c["attempts"] >= job.c["max_attempts"], job.c["dispatch_seq"]),
                    else_=job.c["dispatch_seq"] + 1,
                ),
                dispatched_at=None,
            )
            .returning(
                job.c["id"],
                job.c["state"],
                job.c["dispatch_seq"],
                job.c["kind"],
                job.c["run_after"],
            )
        )
        return statement

    def defer_redispatch(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
    ) -> ReturningUpdate[Any]:
        job = self._job
        statement: ReturningUpdate[Any] = (
            self._statements.defer(job_id, owner=owner, retry_at=retry_at, error=error)
            .values(dispatch_seq=job.c["dispatch_seq"] + 1, dispatched_at=None)
            .returning(job.c["id"], job.c["dispatch_seq"], job.c["kind"], job.c["run_after"])
        )
        return statement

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

    def sweep_candidates(self, *, redispatch_after: timedelta, limit: int) -> Select[Any]:
        """Claimable rows whose message looks lost. One still waiting in the outbox
        (`dispatched_at` null at generation 1 or later) never matches."""
        job = self._job
        return (
            select(
                job.c["id"],
                job.c["project_id"],
                job.c["dispatch_seq"],
                job.c["kind"],
                job.c["run_after"],
            )
            .where(
                job.c["state"] == JobState.READY.value,
                job.c["run_after"] <= func.now(),
                or_(
                    job.c["dispatch_seq"] == 0,
                    job.c["dispatched_at"] < func.now() - literal(redispatch_after, Interval()),
                ),
                ~self._statements.deps_unmet(job),
            )
            .order_by(job.c["run_after"].asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )

    def sweep_first_dispatch(self, job_id: UUID) -> Update:
        job = self._job
        return (
            update(job)
            .where(job.c["id"] == job_id, job.c["dispatch_seq"] == 0)
            .values(dispatch_seq=1, dispatched_at=func.now())
        )

    def sweep_epoch(self) -> Select[Any]:
        return select(func.extract("epoch", func.now()))

    def park_dead_letter(self, dispatch: JobDispatch) -> ReturningUpdate[Any]:
        """Park the row a dead pointer names, only while it is still claimable at that
        generation; the attempt it never got to use is refunded."""
        job = self._job
        return (
            update(job)
            .where(
                job.c["id"] == dispatch.job_id,
                job.c["dispatch_seq"] == dispatch.dispatch_seq,
                or_(
                    job.c["state"] == JobState.READY.value,
                    and_(
                        job.c["state"] == JobState.LEASED.value,
                        job.c["lease_expires_at"] < func.now(),
                    ),
                ),
            )
            .values(
                state=JobState.AWAITING_HUMAN.value,
                lease_owner=None,
                lease_expires_at=None,
                attempts=func.greatest(job.c["attempts"] - 1, 0),
                updated_at=func.now(),
            )
            .returning(job.c["project_id"], job.c["kind"])
        )

    def dead_letter_prompt(self, kind: str, delivery_limit: int) -> str:
        return (
            f"job {kind!r} was delivered {delivery_limit} times and every consumer holding "
            "it died. Answer anything to retry it with a fresh delivery budget."
        )

    def dead_letter_gate(self, project_id: UUID, job_id: UUID, prompt: str) -> ReturningInsert[Any]:
        return (
            insert(self._gates)
            .values(
                project_id=project_id,
                job_id=job_id,
                kind=Job.DELIVERY_EXHAUSTED_GATE_KIND,
                prompt=prompt,
            )
            .returning(self._gates.c["gate_id"])
        )

    def gate_raised(self, gate_id: UUID) -> Select[Any]:
        return select(func.pg_notify("vibey_gate_raised", str(gate_id)))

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
