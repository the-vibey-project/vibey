# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import time
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.sql.elements import ColumnElement

from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)


class PostgresLedgerRepository(PostgresLedgerRepositoryInterface):
    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        appender: EventAppenderInterface | None = None,
        telemetry: RepositoryTelemetryInterface | None = None,
    ) -> None:
        if appender is None:
            appender = LedgerRepository.default_event_appender()
        self._orm = orm
        self._events = OrmTables().table("event")
        self._appender = appender
        # Reports each committed append (`[telemetry.otlp]`); None reports nothing.
        self._telemetry = telemetry

    async def append(self, draft: LedgerEventDraft) -> LedgerEvent:
        started = time.perf_counter()
        async with self._orm.transaction() as conn:
            event = await self._appender.append(conn, draft)
        # After the commit, so only an event that is on the ledger is counted.
        if self._telemetry is not None:
            self._telemetry.record_ledger_append(
                draft.project_id, draft.kind.value, time.perf_counter() - started
            )
        return event

    async def range(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerEvent, ...]:
        return await self._read(project_id, self._events.c["seq"].between(from_seq, to_seq))

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        return await self._read(project_id)

    async def artifacts_of_type(
        self, project_id: UUID, artifact_types: Sequence[str]
    ) -> tuple[LedgerEvent, ...]:
        """The project's `ArtifactProduced` events whose payload's `artifact_type` is one of
        `artifact_types`, in ledger order: a narrow read, so a caller that needs one kind of
        record does not load the whole log."""
        return await self._read(
            project_id,
            self._events.c["kind"] == EventKind.ARTIFACT_PRODUCED.value,
            self._events.c["payload"]["artifact_type"].astext.in_(list(artifact_types)),
        )

    async def latest_seq(self, project_id: UUID) -> int:
        statement = select(func.max(self._events.c["seq"])).where(
            self._events.c["project_id"] == project_id
        )
        async with self._orm.connect() as conn:
            value = await conn.scalar(statement)
        return int(value) if value is not None else 0

    async def _read(
        self, project_id: UUID, *clauses: ColumnElement[bool]
    ) -> tuple[LedgerEvent, ...]:
        statement = (
            select(self._events)
            .where(self._events.c["project_id"] == project_id, *clauses)
            .order_by(self._events.c["seq"])
        )
        async with self._orm.connect() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(LedgerRepository.event_rows().to_event(dict(row)) for row in rows)
