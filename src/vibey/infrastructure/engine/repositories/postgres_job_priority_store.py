# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Final
from uuid import UUID

import asyncpg

from vibey.application.engine.contracts.queue_entry import QueueEntry
from vibey.domain.engine.models.moved_job import MovedJob
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.priority_action import PriorityAction
from vibey.domain.engine.models.priority_change import PriorityChange
from vibey.domain.engine.models.priority_context import PriorityContext
from vibey.domain.engine.models.priority_refusal import PriorityRefusal
from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.models.reorder_conflict import ReorderConflict
from vibey.domain.engine.models.unknown_job import UnknownJob
from vibey.domain.engine.services.interfaces.bump_planner_interface import BumpPlannerInterface
from vibey.domain.engine.services.interfaces.unbump_planner_interface import UnbumpPlannerInterface
from vibey.domain.engine.services.queue_priority import QueuePriority
from vibey.infrastructure.engine.repositories.interfaces.postgres_job_priority_store_interface import (
    PostgresJobPriorityStoreInterface,
)
from vibey.infrastructure.engine.repositories.job_priority_repository import JobPriorityRepository
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.job_row_mapper_interface import (
    JobRowMapperInterface,
)
from vibey.infrastructure.engine.services.interfaces.priority_event_draft_builder_interface import (
    PriorityEventDraftBuilderInterface,
)

type _Connection = asyncpg.pool.PoolConnectionProxy | asyncpg.Connection


class PostgresJobPriorityStore(PostgresJobPriorityStoreInterface):
    """Reorders a project's queue atomically with its ledger record (ADR-0054). Built
    only inside `bootstrap.build_app`, and handed only to the priority service."""

    LOCK_NAMESPACE: Final = "vibey.queue_priority"
    """Folded into the advisory-lock key so it can never collide with another use.
    Not `advisory_lock.PostgresAdvisoryLock`: that holds a session-scoped try-lock on a
    (project, cycle) integration branch; this needs a transaction-scoped lock that waits."""

    def __init__(
        self,
        pool: asyncpg.Pool,
        *,
        bumps: BumpPlannerInterface = QueuePriority.bump_planner(),
        unbumps: UnbumpPlannerInterface = QueuePriority.unbump_planner(),
        drafts: PriorityEventDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: JobRowMapperInterface = JobRepositorySupport.job_rows(),
    ) -> None:
        if drafts is None:
            drafts = JobPriorityRepository.priority_event_drafts()
        self._pool = pool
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
            ids = [
                row["id"]
                for row in await conn.fetch(
                    JobPriorityRepository._DEPENDENCY_CLOSURE, job_id, context.project_id
                )
            ]
            locked = await conn.fetch(JobPriorityRepository._LOCK_CLOSURE, ids, context.project_id)
            held = [row["id"] for row in locked]
            rest = await conn.fetch(JobPriorityRepository._UNFINISHED, context.project_id, held)
            snapshot = await self._snapshot(conn, job_id, [*locked, *rest])
            target = snapshot[job_id]
            # A finished target -- bumped or re-enqueued with priority -- is a recorded
            # no-op, never a refusal (ADR-0054 item 7), as the storm's queue has it.
            plan = self._bumps.plan(job_id, snapshot, finished_ok=True)
            moved: list[MovedJob] = []
            for moving in plan.moved:
                seq = await conn.fetchval(
                    """UPDATE job SET bump_seq = nextval('job_bump_seq'), bump_named = $2,
                              updated_at = now()
                       WHERE id = $1 RETURNING bump_seq""",
                    moving,
                    moving == job_id,
                )
                moved.append(MovedJob(job_id=moving, bump_seq=seq, previous=None))
            if plan.named:
                await conn.execute(
                    "UPDATE job SET bump_named = true, updated_at = now() WHERE id = $1", job_id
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
            locked = await conn.fetch(
                JobPriorityRepository._LOCK_BUMPED, job_id, context.project_id
            )
            held = [row["id"] for row in locked]
            rest = await conn.fetch(JobPriorityRepository._UNFINISHED, context.project_id, held)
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
        async with self._pool.acquire() as conn, conn.transaction():
            await self._appender.append(conn, self._drafts.refused(refusal, at=at))

    async def queue(self, project_id: UUID) -> tuple[QueueEntry, ...]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(JobPriorityRepository._QUEUE, project_id)
        return tuple(
            QueueEntry(job=self._rows.to_record(row), waiting_on=tuple(row["waiting_on"]))
            for row in rows
        )

    @staticmethod
    async def _clear(
        conn: _Connection, ids: tuple[UUID, ...], snapshot: Mapping[UUID, QueuedJob]
    ) -> tuple[MovedJob, ...]:
        """Take `ids` out of the lane; what each held before is what the record shows."""
        await conn.execute(
            """UPDATE job SET bump_seq = NULL, bump_named = false, updated_at = now()
               WHERE id = ANY($1::uuid[])""",
            list(ids),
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
    async def _reordering(self, job_id: UUID, project_id: UUID) -> AsyncIterator[_Connection]:
        """One reorder's transaction, serialised per project, with a lock cycle the
        database broke by aborting this request turned into `ReorderConflict`."""
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                await conn.execute("SELECT pg_advisory_xact_lock($1)", self._key(project_id))
                yield conn
        except asyncpg.exceptions.DeadlockDetectedError as deadlock:
            raise ReorderConflict(job_id) from deadlock

    def _key(self, project_id: UUID) -> int:
        digest = hashlib.sha256(f"{self.LOCK_NAMESPACE}:{project_id}".encode()).digest()
        return int.from_bytes(digest[:8], "big", signed=True)

    async def _snapshot(
        self, conn: _Connection, job_id: UUID, rows: Sequence[asyncpg.Record]
    ) -> Mapping[UUID, QueuedJob]:
        """The planner's view of `rows`, read after their locks were taken. A target the
        rows lack is not in the project the request named."""
        by_id = {row["id"]: row for row in rows}
        if job_id not in by_id:
            raise UnknownJob(job_id)
        edges: dict[UUID, list[UUID]] = {}
        for edge in await conn.fetch(JobPriorityRepository._EDGES, list(by_id)):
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
            )
            for row_id, row in by_id.items()
        }
