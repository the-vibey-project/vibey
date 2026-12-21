# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import datetime
from uuid import UUID

import asyncpg

from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.infrastructure.engine.repositories.gate_notice_store_support import (
    GateNoticeStoreSupport,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_gate_notice_store_interface import (
    PostgresGateNoticeStoreInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.gate_notice_draft_builder_interface import (
    GateNoticeDraftBuilderInterface,
)

type _Connection = asyncpg.pool.PoolConnectionProxy | asyncpg.Connection


class PostgresGateNoticeStore(PostgresGateNoticeStoreInterface):
    """Records gate notices, once each, and reads which are on record."""

    def __init__(
        self,
        pool: asyncpg.Pool,
        *,
        drafts: GateNoticeDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
    ) -> None:
        if drafts is None:
            drafts = GateNoticeStoreSupport.gate_notice_drafts()
        self._pool = pool
        self._drafts = drafts
        self._appender = appender

    async def record(self, notice: GateNotice) -> bool:
        gate_id = str(notice.gate_id)
        number = str(notice.notice)
        async with self._project(notice.project_id) as (conn, cycle, phase, now):
            await conn.execute(
                GateNoticeStoreSupport._LOCK_KEY, f"vibey.gate_notice:{gate_id}:{number}"
            )
            if await conn.fetchval(
                GateNoticeStoreSupport._ON_RECORD,
                notice.project_id,
                list(GateNoticeStoreSupport.NOTICE_KINDS),
                gate_id,
                number,
            ):
                return False
            await self._appender.append(
                conn, self._drafts.draft(notice, cycle=cycle, phase=phase, at=now)
            )
            return True

    async def recorded(self, project_id: UUID) -> Mapping[UUID, frozenset[int]]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                GateNoticeStoreSupport._RECORDED,
                project_id,
                list(GateNoticeStoreSupport.NOTICE_KINDS),
            )
        found: dict[UUID, set[int]] = {}
        for row in rows:
            try:
                gate_id, number = UUID(row["gate_id"]), int(row["notice"])
            except (TypeError, ValueError):
                continue  # not a payload any vibey wrote as a notice
            found.setdefault(gate_id, set()).add(number)
        return {gate_id: frozenset(numbers) for gate_id, numbers in found.items()}

    @asynccontextmanager
    async def _project(
        self, project_id: UUID
    ) -> AsyncIterator[tuple[_Connection, int, Phase, datetime]]:
        """One transaction, and the project's current cycle and phase to file under."""
        async with self._pool.acquire() as conn, conn.transaction():
            row = await conn.fetchrow(GateNoticeStoreSupport._PROJECT, project_id)
            if row is None:
                raise LookupError(f"no project {project_id} to record a gate notice under")
            now = await conn.fetchval("SELECT now()")
            yield conn, row["cycle"], Phase(row["phase"]), now
