# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Postgres-backed hybrid engine dispatch (ADR-0079): what the queue and the ledger say,
and the three trusted events dispatch records.

**Slots in use** are the job table's own: unexpired leases (`lease_expires_at > now()`, the
database's clock) on rows with an assigned engine, across every project, because an
engine's slots belong to its backend -- one Ollama serves every project on the host. A
lease that expired is not a slot in use: its worker is gone and the reaper will requeue it,
which is what makes the count idempotent under replay.

**The cap** is counted from the ledger, never from process memory: the project's
`EngineOverflowSelected` events since the start of the UTC day. A reservation takes the
project's row `FOR NO KEY UPDATE`, counts again, and appends one more event only while
the count is below the cap -- all in one transaction, so two workers can never both take
the last overflow, and a restart forgets nothing. (`NO KEY UPDATE`, as the ULTRA control
store explains, so it never blocks a running worker's ledger writes.)

**Holds** are recorded once per job and attempt, under the same lock, so the wait's start
survives the job leaving the queue and coming back. **Measurements** are appended under it
too, filed under the project's cycle and phase.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import RowMapping, func, select

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.local_session import LocalSession
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.delivery_correlation_interface import (
    DeliveryCorrelationInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.project_row_mapper import (
    ProjectRowMapper,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_engine_dispatch_store_interface import (
    PostgresEngineDispatchStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.repositories.tiered_event_table import TieredEventTable
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)


class PostgresEngineDispatchStore(PostgresEngineDispatchStoreInterface):
    """Declared by `interfaces/engine_dispatch_store_interface.py`; the application's
    `EngineDispatchStorePort`."""

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: ProjectRowMapper = ProjectRepository.project_rows(),
        correlation: DeliveryCorrelationInterface = Correlation.delivery_correlation(),
        tiered: TieredEventTableInterface | None = None,
    ) -> None:
        self._orm = orm
        tables = OrmTables()
        self._projects = tables.table("project")
        self._jobs = tables.table("job")
        self._appender = appender
        self._rows = rows
        self._correlation = correlation
        self._tiered = tiered or TieredEventTable()

    async def in_flight(self, *, excluding: UUID) -> Mapping[EngineId, int]:
        jobs = self._jobs
        statement = (
            select(jobs.c["assigned_engine"], func.count().label("taken"))
            .where(
                jobs.c["state"] == JobState.LEASED.value,
                jobs.c["lease_expires_at"] > func.now(),
                jobs.c["assigned_engine"].is_not(None),
                jobs.c["id"] != excluding,
            )
            .group_by(jobs.c["assigned_engine"])
        )
        async with self._orm.connect() as conn:
            found = (await conn.execute(statement)).mappings().all()
        taken: dict[EngineId, int] = {}
        for row in found:
            # An engine a newer vibey assigned is not one this worker can count against.
            engine = Engine.engine_id_parser().known(str(row["assigned_engine"]))
            if engine is not None:
                taken[engine] = int(row["taken"])
        return taken

    async def slot_wait_started(
        self, project_id: UUID, job_id: UUID, attempt: int
    ) -> datetime | None:
        async with self._orm.connect() as conn:
            return await self._wait_started(conn, project_id, job_id, attempt)

    async def record_slot_wait(
        self, job: JobRecord, *, payload: Mapping[str, object], at: datetime
    ) -> datetime:
        phase = self._job_phase(job)
        async with self._orm.transaction() as conn:
            await self._lock(conn, job.project_id)
            started = await self._wait_started(conn, job.project_id, job.id, job.attempts)
            if started is not None:
                return started
            await self._append(
                conn,
                job.project_id,
                cycle=job.cycle,
                phase=phase,
                kind=EventKind.ENGINE_SLOT_WAIT_STARTED,
                engine_id=None,
                job_id=job.id,
                payload=dict(payload),
                at=at,
            )
            return at

    async def paid_overflow_count(self, project_id: UUID, *, since: datetime) -> int:
        async with self._orm.connect() as conn:
            return await self._count(conn, project_id, since)

    async def reserve_overflow(
        self,
        job: JobRecord,
        *,
        engine_id: EngineId,
        payload: Mapping[str, object],
        cap: int,
        since: datetime,
        at: datetime,
    ) -> bool:
        phase = self._job_phase(job)
        async with self._orm.transaction() as conn:
            await self._lock(conn, job.project_id)
            today = await self._count(conn, job.project_id, since)
            if today >= cap:
                return False
            await self._append(
                conn,
                job.project_id,
                cycle=job.cycle,
                phase=phase,
                kind=EventKind.ENGINE_OVERFLOW_SELECTED,
                engine_id=engine_id,
                job_id=job.id,
                # The count this reservation was granted on, read under the lock: it
                # supersedes the planner's earlier reading.
                payload={
                    **payload,
                    "paid_overflow_today": today,
                    "cap_remaining": cap - today,
                    "cap_remaining_after": cap - today - 1,
                },
                at=at,
            )
            return True

    async def latest_measurement(self, project_id: UUID) -> Mapping[str, object] | None:
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, project_id)
            statement = (
                select(events.c["payload"])
                .where(*self._of_kind(events, project_id, EventKind.ENGINE_DISPATCH_MEASURED))
                .order_by(events.c["seq"].desc())
                .limit(1)
            )
            # Only `record_measurement` writes this kind, and it writes an object.
            payload: dict[str, object] | None = await conn.scalar(statement)
        return payload

    async def local_sessions(
        self,
        project_id: UUID,
        engines: Sequence[EngineId],
        *,
        since: datetime,
        until: datetime,
    ) -> tuple[LocalSession, ...]:
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, project_id)
            statement = (
                select(
                    events.c["engine_id"],
                    func.min(events.c["produced_at"]).label("started_at"),
                    func.max(events.c["produced_at"]).label("ended_at"),
                )
                .where(
                    events.c["project_id"] == project_id,
                    events.c["phase"] == Phase.BUILD.value,
                    events.c["job_id"].is_not(None),
                    events.c["engine_id"].in_([engine.value for engine in engines]),
                    events.c["produced_at"] >= since,
                    events.c["produced_at"] < until,
                )
                .group_by(events.c["job_id"], events.c["engine_id"])
            )
            found = (await conn.execute(statement)).mappings().all()
        return tuple(
            LocalSession(
                engine_id=EngineId(row["engine_id"]),
                started_at=row["started_at"],
                ended_at=row["ended_at"],
            )
            for row in found
        )

    async def record_measurement(
        self, project_id: UUID, *, payload: Mapping[str, object], at: datetime
    ) -> None:
        async with self._orm.transaction() as conn:
            project = self._rows.to_record(dict(await self._lock(conn, project_id)))
            if not isinstance(project.phase, Phase):
                raise WrongPhase(
                    f"project {project_id} is in phase {project.phase.value!r}, which this "
                    "vibey does not know; it will not record a dispatch measurement there"
                )
            await self._append(
                conn,
                project_id,
                cycle=project.cycle,
                phase=project.phase,
                kind=EventKind.ENGINE_DISPATCH_MEASURED,
                engine_id=None,
                job_id=None,
                payload=dict(payload),
                at=at,
            )

    @staticmethod
    def _job_phase(job: JobRecord) -> Phase:
        if not isinstance(job.phase, Phase):
            raise WrongPhase(
                f"job {job.id} is in phase {job.phase.value!r}, which this vibey does not "
                "know; dispatch records nothing for it"
            )
        return job.phase

    def _of_kind(self, events: Any, project_id: UUID, kind: EventKind) -> tuple[Any, ...]:
        return (events.c["project_id"] == project_id, events.c["kind"] == kind.value)

    async def _wait_started(
        self, conn: Any, project_id: UUID, job_id: UUID, attempt: int
    ) -> datetime | None:
        events = await self._tiered.events(conn, project_id)
        statement = select(func.min(events.c["produced_at"])).where(
            *self._of_kind(events, project_id, EventKind.ENGINE_SLOT_WAIT_STARTED),
            events.c["job_id"] == job_id,
            events.c["payload"]["attempt"].astext == str(attempt),
        )
        started: datetime | None = await conn.scalar(statement)
        return started

    async def _lock(self, conn: Any, project_id: UUID) -> RowMapping:
        """The project's row, `FOR NO KEY UPDATE`."""
        statement = (
            select(self._projects)
            .where(self._projects.c["id"] == project_id)
            .with_for_update(key_share=True)
        )
        row: RowMapping | None = (await conn.execute(statement)).mappings().first()
        if row is None:
            raise UnknownProject(f"unknown project {project_id}")
        return row

    async def _count(self, conn: Any, project_id: UUID, since: datetime) -> int:
        events = await self._tiered.events(conn, project_id)
        statement = (
            select(func.count())
            .select_from(events)
            .where(
                *self._of_kind(events, project_id, EventKind.ENGINE_OVERFLOW_SELECTED),
                events.c["produced_at"] >= since,
            )
        )
        return int(await conn.scalar(statement))

    async def _append(
        self,
        conn: Any,
        project_id: UUID,
        *,
        cycle: int,
        phase: Phase,
        kind: EventKind,
        engine_id: EngineId | None,
        job_id: UUID | None,
        payload: dict[str, object],
        at: datetime,
    ) -> None:
        await self._appender.append(
            conn,
            LedgerEventDraft(
                project_id=project_id,
                cycle=cycle,
                phase=phase,
                kind=kind,
                engine_id=engine_id,
                job_id=job_id,
                causation_id=None,
                correlation_id=self._correlation.for_project(project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=at,
                payload=payload,
                digest=Ledger.digest_event(payload),
            ),
        )
