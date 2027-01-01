# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Final
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    ColumnElement,
    Select,
    and_,
    case,
    func,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy import (
    Sequence as DatabaseSequence,
)
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.exc import DBAPIError

from vibey.application.engine.contracts.queue_entry import QueueEntry
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.moved_job import MovedJob
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_change import PriorityChange
from vibey.domain.engine.models.priority_context import PriorityContext
from vibey.domain.engine.models.priority_refusal import PriorityRefusal
from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.models.reorder_conflict import ReorderConflict
from vibey.domain.engine.models.unknown_job import UnknownJob
from vibey.domain.engine.services.claim_order import ClaimOrder
from vibey.domain.engine.services.interfaces.bump_planner_interface import BumpPlannerInterface
from vibey.domain.engine.services.interfaces.unbump_planner_interface import UnbumpPlannerInterface
from vibey.domain.engine.services.queue_priority import QueuePriority
from vibey.infrastructure.engine.repositories.interfaces.postgres_job_priority_store_interface import (
    PostgresJobPriorityStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.job_priority_repository import JobPriorityRepository
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.job_row_mapper_interface import (
    JobRowMapperInterface,
)
from vibey.infrastructure.engine.services.interfaces.priority_event_draft_builder_interface import (
    PriorityEventDraftBuilderInterface,
)


class PostgresJobPriorityStore(PostgresJobPriorityStoreInterface):
    """Reorders a project's queue atomically with its ledger record (ADR-0054). Built
    only inside `bootstrap.build_app`, and handed only to the priority service."""

    LOCK_NAMESPACE: Final = "vibey.queue_priority"
    """Folded into the advisory-lock key so it can never collide with another use.
    Not `advisory_lock.PostgresAdvisoryLock`: that holds a session-scoped try-lock on a
    (project, cycle) integration branch; this needs a transaction-scoped lock that waits."""

    DEADLOCK_DETECTED: Final = "40P01"

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        bumps: BumpPlannerInterface = QueuePriority.bump_planner(),
        unbumps: UnbumpPlannerInterface = QueuePriority.unbump_planner(),
        drafts: PriorityEventDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: JobRowMapperInterface = JobRepositorySupport.job_rows(),
    ) -> None:
        if drafts is None:
            drafts = JobPriorityRepository.priority_event_drafts()
        self._orm = orm
        tables = OrmTables()
        self._jobs = tables.table("job")
        self._edges = tables.table("job_dependency")
        self._bumps = bumps
        self._unbumps = unbumps
        self._drafts = drafts
        self._appender = appender
        self._rows = rows

    async def bump(
        self,
        job_id: UUID,
        *,
        context: PriorityContext,
        at: datetime,
        action: PriorityAction = PriorityAction.BUMP,
    ) -> PriorityChange:
        async with self._reordering(job_id, context.project_id) as conn:
            ids = (await conn.scalars(self._closure(job_id, context.project_id))).all()
            jobs = self._jobs
            reached = or_(jobs.c["id"].in_(ids), self._bumped(context.project_id))
            locked = await self._lock(conn, reached)
            held = [row["id"] for row in locked]
            rest = await self._unfinished(conn, context.project_id, held)
            snapshot = await self._snapshot(conn, job_id, [*locked, *rest])
            target = snapshot[job_id]
            # A finished target -- bumped or re-enqueued with priority -- is a recorded
            # no-op, never a refusal (ADR-0054 item 7), as the storm's queue has it.
            plan = self._bumps.plan(job_id, snapshot, finished_ok=True)
            moved: list[MovedJob] = []
            for moving in plan.moved:
                seq = await conn.scalar(
                    update(jobs)
                    .where(jobs.c["id"] == moving)
                    .values(
                        bump_seq=DatabaseSequence("job_bump_seq").next_value(),
                        bump_named=moving == job_id,
                        updated_at=func.now(),
                    )
                    .returning(jobs.c["bump_seq"])
                )
                assert seq is not None  # nosec B101 -- the row is locked, so it is there
                moved.append(MovedJob(job_id=moving, bump_seq=seq, previous=None))
            if plan.named:
                await conn.execute(
                    update(jobs)
                    .where(jobs.c["id"] == job_id)
                    .values(bump_named=True, updated_at=func.now())
                )
            swept = await self._clear(conn, plan.swept, snapshot)
            note = ""
            if not moved and not plan.named:
                note = (
                    f"it is {target.state.value}; nothing to move"
                    if target.state in QueuePriority.FINISHED_STATES
                    else "it is already bumped; nothing moved"
                )
            change = PriorityChange(
                action=action,
                requested_by=context.requested_by,
                target=job_id,
                moved=tuple(moved),
                kept=plan.kept,
                named=plan.named,
                note=self._skipping(note, plan.skipped),
                swept=swept,
                skipped=plan.skipped,
            )
            await self._appender.append(conn, self._drafts.changed(change, context=context, at=at))
            return change

    async def unbump(
        self, job_id: UUID, *, context: PriorityContext, at: datetime
    ) -> PriorityChange:
        async with self._reordering(job_id, context.project_id) as conn:
            jobs = self._jobs
            reached = and_(
                jobs.c["project_id"] == context.project_id,
                or_(jobs.c["id"] == job_id, self._bumped(context.project_id)),
            )
            locked = await self._lock(conn, reached)
            held = [row["id"] for row in locked]
            rest = await self._unfinished(conn, context.project_id, held)
            snapshot = await self._snapshot(conn, job_id, [*locked, *rest])
            plan = self._unbumps.plan(job_id, snapshot)
            moved = await self._clear(conn, plan.moved, snapshot)
            swept = await self._clear(conn, plan.swept, snapshot)
            change = PriorityChange(
                action=PriorityAction.UNBUMP,
                requested_by=context.requested_by,
                target=job_id,
                moved=moved,
                note=self._skipping(
                    "" if plan.moved else "it is not bumped; nothing moved", plan.skipped
                ),
                swept=swept,
                skipped=plan.skipped,
            )
            await self._appender.append(conn, self._drafts.changed(change, context=context, at=at))
            return change

    async def refuse(self, refusal: PriorityRefusal, *, at: datetime) -> None:
        async with self._orm.transaction() as conn:
            await self._appender.append(conn, self._drafts.refused(refusal, at=at))

    async def queue(self, project_id: UUID) -> tuple[QueueEntry, ...]:
        jobs = self._jobs
        edges = self._edges
        parent = jobs.alias("parent")
        waiting_on = (
            select(
                func.array_agg(
                    aggregate_order_by(
                        edges.c["depends_on_job_id"], edges.c["depends_on_job_id"].asc()
                    )
                )
            )
            .select_from(edges.join(parent, parent.c["id"] == edges.c["depends_on_job_id"]))
            .where(edges.c["job_id"] == jobs.c["id"], parent.c["state"] != JobState.SUCCEEDED.value)
            .scalar_subquery()
        )
        statement = (
            select(*jobs.c, waiting_on.label("waiting_on"))
            .where(jobs.c["project_id"] == project_id, self._live())
            .order_by(
                (jobs.c["state"] == JobState.LEASED.value).desc(),
                jobs.c["bump_seq"].asc().nulls_last(),
                jobs.c["priority"].desc(),
                case((jobs.c["kind"].in_(ClaimOrder.FINISHING_KINDS), 0), else_=1),
                jobs.c["run_after"],
                jobs.c["id"],
            )
        )
        async with self._orm.connect() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(
            QueueEntry(
                job=self._rows.to_record(dict(row)), waiting_on=tuple(row["waiting_on"] or ())
            )
            for row in rows
        )

    def _live(self) -> ColumnElement[bool]:
        """A job that has not finished."""
        return self._jobs.c["state"].not_in(
            sorted(state.value for state in QueuePriority.FINISHED_STATES)
        )

    def _bumped(self, project_id: UUID) -> ColumnElement[bool]:
        jobs = self._jobs
        return and_(
            jobs.c["project_id"] == project_id, jobs.c["bump_seq"].is_not(None), self._live()
        )

    def _closure(self, job_id: UUID, project_id: UUID) -> Select[Any]:
        """The target and everything it depends on, stopping at finished rows."""
        jobs = self._jobs
        edges = self._edges
        seed = (
            select(jobs.c["id"])
            .where(jobs.c["id"] == job_id, jobs.c["project_id"] == project_id)
            .cte("closure", recursive=True)
        )
        current = jobs.alias("cj")
        step = (
            select(edges.c["depends_on_job_id"])
            .select_from(
                seed.join(current, current.c["id"] == seed.c["id"]).join(
                    edges, edges.c["job_id"] == seed.c["id"]
                )
            )
            .where(
                current.c["state"].not_in(
                    sorted(state.value for state in QueuePriority.FINISHED_STATES)
                )
            )
        )
        closure = seed.union(step)
        return select(closure.c["id"])

    async def _lock(self, conn: Any, reached: ColumnElement[bool]) -> Sequence[Mapping[str, Any]]:
        """Lock the reached rows `FOR NO KEY UPDATE`, in id order, and read them."""
        statement = (
            self._planned()
            .where(reached)
            .order_by(self._jobs.c["id"])
            .with_for_update(key_share=True)
        )
        return [dict(row) for row in (await conn.execute(statement)).mappings().all()]

    async def _unfinished(
        self, conn: Any, project_id: UUID, held: Sequence[UUID]
    ) -> Sequence[Mapping[str, Any]]:
        jobs = self._jobs
        statement = self._planned().where(
            jobs.c["project_id"] == project_id, self._live(), jobs.c["id"].not_in(held)
        )
        return [dict(row) for row in (await conn.execute(statement)).mappings().all()]

    def _planned(self) -> Select[Any]:
        """The columns the planner reads of a job."""
        columns = (
            "id",
            "phase",
            "kind",
            "state",
            "priority",
            "run_after",
            "bump_seq",
            "bump_named",
        )
        return select(*(self._jobs.c[name] for name in columns))

    async def _clear(
        self, conn: Any, ids: tuple[UUID, ...], snapshot: Mapping[UUID, QueuedJob]
    ) -> tuple[MovedJob, ...]:
        """Take `ids` out of the lane; what each held before is what the record shows."""
        jobs = self._jobs
        await conn.execute(
            update(jobs)
            .where(jobs.c["id"].in_(list(ids)))
            .values(bump_seq=None, bump_named=False, updated_at=func.now())
        )
        return tuple(
            MovedJob(job_id=job_id, bump_seq=None, previous=snapshot[job_id].bump_seq)
            for job_id in ids
        )

    @staticmethod
    def _skipping(note: str, skipped: tuple[UUID, ...]) -> str:
        """Say so when a job was left in the lane because this vibey cannot write it --
        its phase or state is one a newer vibey wrote -- or because one such job needs it."""
        if not skipped:
            return note
        left = (
            f"left in the lane: {len(skipped)} job{'' if len(skipped) == 1 else 's'} this "
            "vibey cannot write, or that one of them needs"
        )
        return f"{note}; {left}" if note else left

    @asynccontextmanager
    async def _reordering(self, job_id: UUID, project_id: UUID) -> AsyncIterator[Any]:
        """One reorder's transaction, serialised per project, with a lock cycle the
        database broke by aborting this request turned into `ReorderConflict`."""
        try:
            async with self._orm.transaction() as conn:
                key = literal(self._key(project_id), BigInteger)
                await conn.execute(select(func.pg_advisory_xact_lock(key)))
                yield conn
        except DBAPIError as error:
            if getattr(error.orig, "sqlstate", None) != self.DEADLOCK_DETECTED:
                raise
            raise ReorderConflict(job_id) from error

    def _key(self, project_id: UUID) -> int:
        digest = hashlib.sha256(f"{self.LOCK_NAMESPACE}:{project_id}".encode()).digest()
        return int.from_bytes(digest[:8], "big", signed=True)

    async def _snapshot(
        self, conn: Any, job_id: UUID, rows: Sequence[Mapping[str, Any]]
    ) -> Mapping[UUID, QueuedJob]:
        """The planner's view of `rows`, read after their locks were taken. A target the
        rows lack is not in the project the request named."""
        by_id = {row["id"]: row for row in rows}
        if job_id not in by_id:
            raise UnknownJob(job_id)
        edges: dict[UUID, list[UUID]] = {}
        links = self._edges
        within = select(links.c["job_id"], links.c["depends_on_job_id"]).where(
            links.c["job_id"].in_(list(by_id)), links.c["depends_on_job_id"].in_(list(by_id))
        )
        for edge in (await conn.execute(within)).mappings().all():
            edges.setdefault(edge["job_id"], []).append(edge["depends_on_job_id"])
        return {
            row_id: QueuedJob(
                id=row_id,
                state=self._rows.state(row["state"]),
                priority=row["priority"],
                run_after=row["run_after"],
                bump_seq=row["bump_seq"],
                depends_on=tuple(sorted(edges.get(row_id, ()))),
                bump_named=row["bump_named"],
                phase_known=isinstance(self._rows.phase(row["phase"]), Phase),
                kind=row["kind"],
            )
            for row_id, row in by_id.items()
        }
