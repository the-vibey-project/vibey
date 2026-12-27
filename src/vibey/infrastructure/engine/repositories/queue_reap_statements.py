# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The queue reaper's statements (ADR-0056), as SQLAlchemy Core.

Nothing here executes anything, and every value is a bound parameter.
"""

from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import Select, Text, Update, func, literal, select, tuple_, update
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.sql.dml import ReturningInsert

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.infrastructure.engine.repositories.interfaces.job_statements_interface import (
    JobStatementsInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.queue_reap_statements_interface import (
    QueueReapStatementsInterface,
)
from vibey.infrastructure.engine.repositories.job_statements import JobStatements
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class QueueReapStatements(QueueReapStatementsInterface):
    """What `PostgresQueueReapStore` reads and writes."""

    def __init__(self, *, jobs: JobStatementsInterface | None = None) -> None:
        tables = OrmTables()
        self._job = tables.table("job")
        self._dependencies = tables.table("job_dependency")
        self._events = tables.table("event")
        self._gates = tables.table("human_gate")
        self._projects = tables.table("project")
        self._statements = JobStatements() if jobs is None else jobs

    def now(self) -> Select[Any]:
        return select(func.now())

    def expired(self, phases: Sequence[str]) -> Select[Any]:
        job = self._job
        return (
            self._lease_columns()
            .where(*self._expired_lease(), sql_cast(job.c["phase"], Text).in_(list(phases)))
            .order_by(job.c["lease_expires_at"], job.c["id"])
        )

    def expired_one(self, job_id: UUID) -> Select[Any]:
        """One expired lease, locked, or nothing another reaper holds."""
        return (
            self._lease_columns()
            .where(self._job.c["id"] == job_id, *self._expired_lease())
            .with_for_update(skip_locked=True)
        )

    def requeue(self, job_id: UUID) -> Update:
        """A generation above 0 means the RabbitMQ backend dispatched the row (ADR-0044
        §4): only the message that names the next one can have it claimed again."""
        job = self._job
        generation = job.c["dispatch_seq"]
        return (
            update(job)
            .where(job.c["id"] == job_id)
            .values(
                state=JobState.READY.value,
                lease_owner=None,
                lease_expires_at=None,
                run_after=func.greatest(job.c["run_after"], func.now()),
                updated_at=func.now(),
                dispatch_seq=func.coalesce(func.nullif(generation, 0) + 1, 0),
                dispatched_at=None,
            )
            .returning(
                job.c["id"],
                job.c["project_id"],
                job.c["dispatch_seq"],
                job.c["kind"],
                job.c["run_after"],
            )
        )

    def park_leased(self, job_id: UUID) -> Update:
        job = self._job
        return (
            update(job)
            .where(job.c["id"] == job_id)
            .values(
                state=JobState.AWAITING_HUMAN.value,
                lease_owner=None,
                lease_expires_at=None,
                attempts=func.greatest(job.c["attempts"] - 1, 0),
                updated_at=func.now(),
            )
        )

    def raise_gate(self, values: Mapping[str, object]) -> ReturningInsert[Any]:
        return insert(self._gates).values(dict(values)).returning(self._gates.c["gate_id"])

    def ready(self, phases: Sequence[str]) -> Select[Any]:
        """Claimable work per project, and how long the oldest of it has waited: since it
        was due, or since its last dependency finished, whichever is later."""
        job = self._job
        dependencies = self._dependencies
        parent = job.alias("parent")
        unblocked = (
            select(func.max(parent.c["updated_at"]))
            .select_from(
                dependencies.join(parent, parent.c["id"] == dependencies.c["depends_on_job_id"])
            )
            .where(dependencies.c["job_id"] == job.c["id"])
            .scalar_subquery()
        )
        since = func.greatest(job.c["run_after"], func.coalesce(unblocked, job.c["run_after"]))
        return (
            select(
                job.c["project_id"],
                func.count().label("ready"),
                func.min(since).label("since"),
                func.now().label("observed_at"),
            )
            .where(
                job.c["state"] == JobState.READY.value,
                job.c["run_after"] <= func.now(),
                sql_cast(job.c["phase"], Text).in_(list(phases)),
                ~self._statements.deps_unmet(job),
            )
            .group_by(job.c["project_id"])
            .order_by(job.c["project_id"])
        )

    def parked_count(self, kind: str, queue: str) -> Select[Any]:
        job = self._job
        return (
            select(func.count())
            .select_from(job)
            .where(job.c["kind"] == kind, job.c["payload"]["queue"].astext == queue)
        )

    def parked_anywhere(self, kind: str, key: str) -> Select[Any]:
        job = self._job
        return (
            select(job.c["id"])
            .where(job.c["kind"] == kind, job.c["idempotency_key"] == key)
            .limit(1)
        )

    def park_dead_letter(self, values: Mapping[str, object]) -> ReturningInsert[Any]:
        job = self._job
        return (
            insert(job)
            .values({**values, "state": JobState.AWAITING_HUMAN.value})
            .on_conflict_do_nothing(index_elements=[job.c["project_id"], job.c["idempotency_key"]])
            .returning(job.c["id"])
        )

    def lock_key(self, key: str) -> Select[Any]:
        return select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0)))

    def latest_sighting(self, sighting: Sequence[str]) -> Select[Any]:
        events = self._events
        return (
            select(events.c["payload"]["action"].astext)
            .where(
                *self._sightings(), tuple_(*self._sighting_key()) == tuple_(*map(literal, sighting))
            )
            .order_by(events.c["produced_at"].desc(), events.c["seq"].desc())
            .limit(1)
        )

    def open_sightings(self) -> Select[Any]:
        """Each sighting's latest record, where that record still surfaces it."""
        events = self._events
        key = self._sighting_key()
        labels = [f"key_{index}" for index in range(len(key))]
        rank = func.row_number().over(
            partition_by=key,
            order_by=[events.c["produced_at"].desc(), events.c["seq"].desc()],
        )
        latest = (
            select(
                events.c["project_id"],
                events.c["payload"],
                rank.label("rank"),
                *(part.label(label) for part, label in zip(key, labels, strict=True)),
            )
            .where(*self._sightings())
            .subquery("latest")
        )
        return (
            select(latest.c["project_id"], latest.c["payload"])
            .where(
                latest.c["rank"] == 1,
                latest.c["payload"]["action"].astext == ReapAction.SURFACE.value,
            )
            .order_by(*(latest.c[label] for label in labels))
        )

    def project(self, project_id: UUID) -> Select[Any]:
        projects = self._projects
        return select(projects.c["cycle"], projects.c["phase"]).where(
            projects.c["id"] == project_id
        )

    def _lease_columns(self) -> Select[Any]:
        job = self._job
        names = (
            "id",
            "project_id",
            "cycle",
            "phase",
            "kind",
            "attempts",
            "max_attempts",
            "lease_expires_at",
        )
        return select(*(job.c[name] for name in names))

    def _expired_lease(self) -> tuple[Any, ...]:
        job = self._job
        return (job.c["state"] == JobState.LEASED.value, job.c["lease_expires_at"] < func.now())

    def _sightings(self) -> tuple[Any, ...]:
        events = self._events
        actions = (ReapAction.SURFACE.value, ReapAction.CLEARED.value)
        return (
            events.c["kind"] == EventKind.QUEUE_REAPED.value,
            events.c["payload"]["action"].astext.in_(actions),
        )

    def _sighting_key(self) -> list[Any]:
        """The columns `ReapVerdict.sighting` names, in its order."""
        payload = self._events.c["payload"]
        return [
            func.coalesce(payload["source"].astext, "broker"),
            payload["queue"].astext,
            payload["condition"].astext,
            payload["object"].astext,
            func.coalesce(payload["episode"].astext, ""),
        ]
