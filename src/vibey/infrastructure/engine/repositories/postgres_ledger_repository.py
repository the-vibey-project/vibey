# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import time
from collections.abc import Sequence
from uuid import UUID

import asyncpg

from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)


class PostgresLedgerRepository(PostgresLedgerRepositoryInterface):
    def __init__(
        self,
        pool: asyncpg.Pool,
        *,
        appender: EventAppenderInterface | None = None,
        telemetry: RepositoryTelemetryInterface | None = None,
    ) -> None:
        if appender is None:
            appender = LedgerRepository.default_event_appender()
        self._pool = pool
        self._appender = appender
        # Reports each committed append (`[telemetry.otlp]`); None reports nothing.
        self._telemetry = telemetry

    async def append(self, draft: LedgerEventDraft) -> LedgerEvent:
        started = time.perf_counter()
        async with self._pool.acquire() as conn, conn.transaction():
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
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM event
                WHERE project_id = $1 AND seq BETWEEN $2 AND $3
                ORDER BY seq
                """,
                project_id,
                from_seq,
                to_seq,
            )
            return tuple(LedgerRepository.event_rows().to_event(r) for r in rows)

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM event WHERE project_id = $1 ORDER BY seq", project_id
            )
            return tuple(LedgerRepository.event_rows().to_event(r) for r in rows)

    async def artifacts_of_type(
        self, project_id: UUID, artifact_types: Sequence[str]
    ) -> tuple[LedgerEvent, ...]:
        """The project's `ArtifactProduced` events whose payload's `artifact_type` is one of
        `artifact_types`, in ledger order: a narrow read, so a caller that needs one kind of
        record does not load the whole log."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM event
                WHERE project_id = $1 AND kind = $2
                  AND payload->>'artifact_type' = ANY($3::text[])
                ORDER BY seq
                """,
                project_id,
                EventKind.ARTIFACT_PRODUCED.value,
                list(artifact_types),
            )
            return tuple(LedgerRepository.event_rows().to_event(r) for r in rows)

    async def latest_seq(self, project_id: UUID) -> int:
        async with self._pool.acquire() as conn:
            value = await conn.fetchval(
                "SELECT max(seq) FROM event WHERE project_id = $1", project_id
            )
            return int(value) if value is not None else 0
