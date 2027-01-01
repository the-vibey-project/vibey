# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job queue's statements as SQLAlchemy Core: one definition for every queue writer.

Nothing here executes anything. Every value is a bound parameter, so nothing is ever
formatted into SQL text.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Delete,
    FromClause,
    Interval,
    Select,
    Text,
    Update,
    case,
    cast,
    delete,
    exists,
    func,
    literal,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import Insert, insert
from sqlalchemy.sql.dml import ReturningInsert, ReturningUpdate

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.claim_order import ClaimOrder
from vibey.infrastructure.engine.repositories.interfaces.job_statements_interface import (
    JobStatementsInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class JobStatements(JobStatementsInterface):
    """Holds only the two mapped tables, so one is built wherever it is needed."""

    # A job in one of these states will never run again.
    SETTLED = (JobState.SUCCEEDED.value, JobState.FAILED.value, JobState.CANCELLED.value)

    # The phases this vibey can run; the claim selects only these (vibey#287).
    KNOWN_PHASES = tuple(phase.value for phase in Phase)
    # The retry ladder of `nack`: 2 s doubling per attempt, at most 15 min, then jittered.
    BACKOFF_BASE = timedelta(seconds=2)
    BACKOFF_CAP = timedelta(minutes=15)

    def __init__(self) -> None:
        tables = OrmTables()
        self._jobs = tables.table("job")
        self._dependencies = tables.table("job_dependency")
        self._projects = tables.table("project")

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

    def delete_dependencies(self, job_id: UUID, depends_on: Sequence[UUID]) -> Delete:
        return delete(self._dependencies).where(
            self._dependencies.c["job_id"] == job_id,
            self._dependencies.c["depends_on_job_id"].in_(list(depends_on)),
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

    def claimable(self, job: FromClause) -> tuple[ColumnElement[bool], ...]:
        """Ready, due, of a phase this vibey runs, in a project still standing, and
        waiting on nothing."""
        projects = self._projects
        return (
            job.c["state"] == JobState.READY.value,
            job.c["run_after"] <= func.now(),
            cast(job.c["phase"], Text).in_(self.KNOWN_PHASES),
            ~exists().where(
                projects.c["id"] == job.c["project_id"],
                cast(projects.c["phase"], Text) == "abandoned",
            ),
            ~self.deps_unmet(job),
        )

    def deps_unmet(self, job: FromClause) -> ColumnElement[bool]:
        parent = self._jobs.alias("p")
        dependencies = self._dependencies
        return exists().where(
            dependencies.c["job_id"] == job.c["id"],
            dependencies.c["depends_on_job_id"] == parent.c["id"],
            parent.c["state"] != JobState.SUCCEEDED.value,
        )

    def claim(self, project_id: UUID, *, owner: str, lease: timedelta) -> ReturningUpdate[Any]:
        jobs = self._jobs
        j = jobs.alias("j")
        pick = (
            select(j.c["id"])
            .where(j.c["project_id"] == project_id, *self.claimable(j))
            .order_by(*self._claim_order(j))
            .limit(1)
            .with_for_update(skip_locked=True)
            .scalar_subquery()
        )
        return (
            update(jobs)
            .where(jobs.c["id"] == pick)
            .values(
                state=JobState.LEASED.value,
                lease_owner=owner,
                lease_expires_at=self._from_now(lease),
                attempts=jobs.c["attempts"] + 1,
                updated_at=func.now(),
            )
            .returning(*jobs.c)
        )

    def claimable_projects(self) -> Select[Any]:
        """Every project holding a claimable job, ordered by the best one each holds."""
        j = self._jobs.alias("j")
        best = (
            select(
                j.c["project_id"],
                j.c["bump_seq"],
                j.c["priority"],
                j.c["kind"],
                j.c["run_after"],
                j.c["id"],
            )
            .distinct(j.c["project_id"])
            .where(*self.claimable(j))
            .order_by(j.c["project_id"], *self._claim_order(j))
            .subquery("best")
        )
        return select(best.c["project_id"]).order_by(*self._claim_order(best))

    def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> ReturningUpdate[Any]:
        return (
            self._leased_by(job_id, owner)
            .values(lease_expires_at=self._from_now(lease))
            .returning(*self._jobs.c)
        )

    def ack(self, job_id: UUID, *, owner: str) -> ReturningUpdate[Any]:
        return (
            self._owned_by(job_id, owner)
            .values(
                state=JobState.SUCCEEDED.value,
                lease_owner=None,
                lease_expires_at=None,
                updated_at=func.now(),
            )
            .returning(*self._jobs.c)
        )

    def nack(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object]
    ) -> ReturningUpdate[Any]:
        jobs = self._jobs
        # Typed with the column's own enum: an untyped string renders as VARCHAR, which
        # PostgreSQL will not assign to a `job_state` column.
        state = jobs.c["state"].type
        backoff = func.least(
            func.power(2, jobs.c["attempts"]) * literal(self.BACKOFF_BASE, Interval()),
            literal(self.BACKOFF_CAP, Interval()),
        )
        return (
            self._owned_by(job_id, owner)
            .values(
                state=case(
                    (
                        jobs.c["attempts"] >= jobs.c["max_attempts"],
                        literal(JobState.FAILED.value, state),
                    ),
                    else_=literal(JobState.READY.value, state),
                ),
                lease_owner=None,
                lease_expires_at=None,
                run_after=func.now() + backoff * func.random(),
                last_error=dict(error),
                updated_at=func.now(),
            )
            .returning(*jobs.c)
        )

    def park(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object] | None = None
    ) -> ReturningUpdate[Any]:
        recorded = {} if error is None else {"last_error": dict(error)}
        return (
            self._owned_by(job_id, owner)
            .values(
                **recorded,
                state=JobState.AWAITING_HUMAN.value,
                lease_owner=None,
                lease_expires_at=None,
                attempts=self._attempt_refunded(),
                updated_at=func.now(),
            )
            .returning(*self._jobs.c)
        )

    def replace_payload(self, job_id: UUID, payload: Mapping[str, object]) -> ReturningUpdate[Any]:
        jobs = self._jobs
        waiting = (JobState.READY, JobState.AWAITING_HUMAN, JobState.AWAITING_CAPACITY)
        return (
            update(jobs)
            .where(jobs.c["id"] == job_id, jobs.c["state"].in_([s.value for s in waiting]))
            .values(payload=dict(payload), updated_at=func.now())
            .returning(jobs.c["id"])
        )

    def grant_attempts(
        self, job_id: UUID, *, owner: str, max_attempts: int
    ) -> ReturningUpdate[Any]:
        return (
            self._owned_by(job_id, owner)
            .where(self._jobs.c["max_attempts"] < max_attempts)
            .values(max_attempts=max_attempts, updated_at=func.now())
            .returning(*self._jobs.c)
        )

    def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> ReturningUpdate[Any]:
        return (
            self._leased_by(job_id, owner)
            .values(
                state=JobState.READY.value,
                lease_owner=None,
                lease_expires_at=None,
                attempts=self._attempt_refunded(),
                run_after=retry_at,
                **({} if keep_last_error else {"last_error": dict(error)}),
                updated_at=func.now(),
            )
            .returning(*self._jobs.c)
        )

    def assign_engine(self, job_id: UUID, *, owner: str, engine_id: EngineId) -> Update:
        return self._leased_by(job_id, owner).values(
            assigned_engine=engine_id.value, updated_at=func.now()
        )

    def recover_leased(self, project_id: UUID | None) -> Update:
        jobs = self._jobs
        statement = (
            update(jobs)
            .where(jobs.c["state"] == JobState.LEASED.value)
            .values(
                state=JobState.READY.value,
                lease_owner=None,
                lease_expires_at=None,
                assigned_engine=None,
                run_after=func.greatest(jobs.c["run_after"], func.now()),
                updated_at=func.now(),
            )
        )
        if project_id is None:
            return statement
        return statement.where(jobs.c["project_id"] == project_id)

    def count_leased(self, project_id: UUID | None) -> Select[Any]:
        jobs = self._jobs
        statement = (
            select(func.count()).select_from(jobs).where(jobs.c["state"] == JobState.LEASED.value)
        )
        if project_id is None:
            return statement
        return statement.where(jobs.c["project_id"] == project_id)

    @staticmethod
    def _claim_order(job: FromClause) -> tuple[ColumnElement[Any], ...]:
        """The order jobs are claimed in: bumped first, then priority, then the jobs that
        finish a built item, then age and id."""
        return (
            job.c["bump_seq"].asc().nulls_last(),
            job.c["priority"].desc(),
            case((job.c["kind"].in_(ClaimOrder.FINISHING_KINDS), 0), else_=1),
            job.c["run_after"].asc(),
            job.c["id"].asc(),
        )

    def _owned_by(self, job_id: UUID, owner: str) -> Update:
        """The row a settlement may move: only while this owner holds it."""
        jobs = self._jobs
        return update(jobs).where(jobs.c["id"] == job_id, jobs.c["lease_owner"] == owner)

    def _leased_by(self, job_id: UUID, owner: str) -> Update:
        return self._owned_by(job_id, owner).where(self._jobs.c["state"] == JobState.LEASED.value)

    def _attempt_refunded(self) -> ColumnElement[int]:
        return func.greatest(self._jobs.c["attempts"] - 1, 0)

    @staticmethod
    def _from_now(lease: timedelta) -> ColumnElement[datetime]:
        return func.now() + literal(lease, Interval())
