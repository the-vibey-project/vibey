# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`LedgerRotationRecordInterface` over PostgreSQL. It reads, and appends one kind of event."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.ledger_rotation_record_interface import (
    LedgerRotationRecordInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.correlation import Correlation
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_rotation_record_interface import (
    PostgresLedgerRotationRecordInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.tiered_event_table import TieredEventTable


class PostgresLedgerRotationRecord(
    PostgresLedgerRotationRecordInterface, LedgerRotationRecordInterface
):
    def __init__(
        self,
        orm: PostgresOrmInterface,
        ledger: PostgresLedgerRepositoryInterface,
        *,
        tiered: TieredEventTableInterface | None = None,
    ) -> None:
        self._orm = orm
        self._ledger = ledger
        self._tiered = tiered or TieredEventTable()
        self._segments = OrmTables().table("ledger_segment")

    async def latest_seq(self, project_id: UUID) -> int:
        return await self._ledger.latest_seq(project_id)

    async def sealed_through(self, project_id: UUID) -> int:
        # The range only: a sweep must not load the segments' bytes.
        statement = select(func.max(self._segments.c["last_seq"])).where(
            self._segments.c["project_id"] == project_id
        )
        async with self._orm.connect() as conn:
            return int(await conn.scalar(statement) or 0)

    async def sealed_recorded(self, project_id: UUID, segment_digest: str) -> bool:
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, project_id)
            statement = (
                select(events.c["seq"])
                .where(
                    events.c["project_id"] == project_id,
                    events.c["kind"] == EventKind.LEDGER_SEGMENT_SEALED.value,
                    events.c["payload"]["segment_digest"].astext == segment_digest,
                )
                .limit(1)
            )
            return await conn.scalar(statement) is not None

    async def record_sealed(self, job: JobRecord, payload: Mapping[str, object]) -> None:
        if not isinstance(job.phase, Phase):
            raise ValueError(f"job {job.id} is of a phase this vibey does not know")
        body = dict(payload)
        await self._ledger.append(
            LedgerEventDraft(
                project_id=job.project_id,
                cycle=job.cycle,
                phase=job.phase,
                kind=EventKind.LEDGER_SEGMENT_SEALED,
                engine_id=None,
                job_id=job.id,
                causation_id=None,
                correlation_id=Correlation.delivery_correlation().for_project(job.project_id).value,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload=body,
                digest=Ledger.digest_event(body),
            )
        )
