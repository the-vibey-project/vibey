# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.gate_notice import GateNotice
from vibey.infrastructure.engine.repositories.gate_notice_store_support import (
    GateNoticeStoreSupport,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_gate_notice_store_interface import (
    PostgresGateNoticeStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.tiered_event_table import TieredEventTable
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.gate_notice_draft_builder_interface import (
    GateNoticeDraftBuilderInterface,
)


class PostgresGateNoticeStore(PostgresGateNoticeStoreInterface):
    """Records gate notices, once each, and reads which are on record."""

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        drafts: GateNoticeDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        tiered: TieredEventTableInterface | None = None,
    ) -> None:
        if drafts is None:
            drafts = GateNoticeStoreSupport.gate_notice_drafts()
        self._orm = orm
        tables = OrmTables()
        self._projects = tables.table("project")
        self._drafts = drafts
        self._appender = appender
        self._tiered = tiered or TieredEventTable()

    async def record(self, notice: GateNotice) -> bool:
        gate_id = str(notice.gate_id)
        number = str(notice.notice)
        async with self._project(notice.project_id) as (conn, cycle, phase, now):
            key = func.hashtextextended(f"vibey.gate_notice:{gate_id}:{number}", 0)
            await conn.execute(select(func.pg_advisory_xact_lock(key)))
            events = await self._tiered.events(conn, notice.project_id)
            on_record = (
                select(events.c["seq"])
                .where(
                    *self._notices(events, notice.project_id),
                    events.c["payload"]["gate_id"].astext == gate_id,
                    events.c["payload"]["notice"].astext == number,
                )
                .limit(1)
            )
            if await conn.scalar(on_record) is not None:
                return False
            await self._appender.append(
                conn, self._drafts.draft(notice, cycle=cycle, phase=phase, at=now)
            )
            return True

    async def recorded(self, project_id: UUID) -> Mapping[UUID, frozenset[int]]:
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, project_id)
            payload = events.c["payload"]
            statement = select(
                payload["gate_id"].astext.label("gate_id"),
                payload["notice"].astext.label("notice"),
            ).where(*self._notices(events, project_id))
            rows = (await conn.execute(statement)).mappings().all()
        found: dict[UUID, set[int]] = {}
        for row in rows:
            try:
                gate_id, number = UUID(row["gate_id"]), int(row["notice"])
            except (TypeError, ValueError):
                continue  # not a payload any vibey wrote as a notice
            found.setdefault(gate_id, set()).add(number)
        return {gate_id: frozenset(numbers) for gate_id, numbers in found.items()}

    def _notices(self, events: Any, project_id: UUID) -> tuple[Any, ...]:
        """The project's gate-notice events, of either kind."""
        return (
            events.c["project_id"] == project_id,
            events.c["kind"].in_(GateNoticeStoreSupport.NOTICE_KINDS),
        )

    @asynccontextmanager
    async def _project(self, project_id: UUID) -> AsyncIterator[tuple[Any, int, Phase, datetime]]:
        """One transaction, and the project's current cycle and phase to file under."""
        projects = self._projects
        current = select(projects.c["cycle"], projects.c["phase"]).where(
            projects.c["id"] == project_id
        )
        async with self._orm.transaction() as conn:
            row = (await conn.execute(current)).mappings().first()
            if row is None:
                raise LookupError(f"no project {project_id} to record a gate notice under")
            now = await conn.scalar(select(func.now()))
            yield conn, row["cycle"], Phase(row["phase"]), now
