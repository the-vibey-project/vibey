# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import time
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.sql.elements import ColumnElement

from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.interfaces.ledger_restatement_interface import (
    LedgerRestatementInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_restatement import LedgerRestatement
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_repository_interface import (
    PostgresLedgerRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.repositories.tiered_event_table import TieredEventTable
from vibey.infrastructure.engine.services.credential_redactor import CredentialRedactor
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.tiered_event_merger_interface import (
    TieredEventMergerInterface,
)
from vibey.infrastructure.engine.services.jsonb_payload import JsonbPayload
from vibey.infrastructure.engine.services.tiered_event_merger import TieredEventMerger


class PostgresLedgerRepository(PostgresLedgerRepositoryInterface):
    """The append-only event ledger.

    Every read also sees sealed segments (vibey#114, ADR-0138 condition 2.4): raw rows win,
    and a segment is opened only for a seq they lack. `range` and `all_for_project` merge the
    two here; the narrow reads select from `TieredEventTable`.

    `append` adds nothing when a job would only restate its own latest entry
    (`LedgerRestatement`, vibey#1887) and returns the stored event instead. The check takes
    no lock: a concurrently written twin is appended again, and readers still de-duplicate by
    identity.
    """

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        appender: EventAppenderInterface | None = None,
        telemetry: RepositoryTelemetryInterface | None = None,
        segments: LedgerSegmentStoreInterface | None = None,
        tiers: TieredEventMergerInterface | None = None,
        restatements: LedgerRestatementInterface | None = None,
        tiered: TieredEventTableInterface | None = None,
    ) -> None:
        if appender is None:
            appender = LedgerRepository.default_event_appender()
        self._orm = orm
        self._events = OrmTables().table("event")
        self._appender = appender
        # Reports each committed append (`[telemetry.otlp]`); None reports nothing.
        self._telemetry = telemetry
        self._segments = segments or PostgresLedgerSegmentStore(orm)
        self._tiered = tiered or TieredEventTable()
        self._tiers = tiers or TieredEventMerger(LedgerRepository.event_rows())
        self._restatements = restatements or LedgerRestatement()

    async def append(self, draft: LedgerEventDraft) -> LedgerEvent:
        restated = await self._restated(draft)
        if restated is not None:
            return restated
        started = time.perf_counter()
        async with self._orm.transaction() as conn:
            event = await self._appender.append(conn, draft)
        # After the commit, so only an event that is on the ledger is counted.
        if self._telemetry is not None:
            self._telemetry.record_ledger_append(
                draft.project_id, draft.kind.value, time.perf_counter() - started
            )
        return event

    async def _restated(self, draft: LedgerEventDraft) -> LedgerEvent | None:
        """The stored event `draft` would only repeat, or None when it must be appended."""
        identity = self._restatements.identity(
            draft.kind, draft.payload, job_id=draft.job_id, causation_id=draft.causation_id
        )
        if identity is None:
            return None
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, draft.project_id)
            statement = (
                select(events)
                .where(
                    events.c["project_id"] == draft.project_id,
                    events.c["kind"].in_(sorted(kind.value for kind in identity.kinds)),
                    *(
                        ()
                        if identity.field is None
                        else (events.c["payload"][identity.field].astext == identity.value,)
                    ),
                )
                .order_by(events.c["seq"].desc())
                .limit(1)
            )
            row = (await conn.execute(statement)).mappings().first()
        if row is None:
            return None
        latest = LedgerRepository.event_rows().to_event(dict(row))
        # The digest of what an append would store, as `ConnectionEventAppender` takes it.
        stored = JsonbPayload.stored_form(CredentialRedactor.redact_payload(draft.payload))
        restates = self._restatements.restates(
            latest,
            job_id=draft.job_id,
            cycle=draft.cycle,
            phase=draft.phase,
            kind=draft.kind,
            digest=Ledger.digest_event(stored),
        )
        return latest if restates else None

    async def range(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerEvent, ...]:
        # Raw first, segments second: a row that leaves between the two is in a segment.
        raw = await self._raw(project_id, self._events.c["seq"].between(from_seq, to_seq))
        held = await self._segments.segments(project_id, from_seq=from_seq, to_seq=to_seq)
        return self._tiers.merge(project_id, raw, held, from_seq=from_seq, to_seq=to_seq)

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        raw = await self._raw(project_id)
        held = await self._segments.segments_for_project(project_id)
        return self._tiers.merge(
            project_id, raw, held, from_seq=1, to_seq=TieredEventMerger.LAST_SEQ
        )

    async def artifacts_of_type(
        self, project_id: UUID, artifact_types: Sequence[str]
    ) -> tuple[LedgerEvent, ...]:
        """The project's `ArtifactProduced` events whose payload's `artifact_type` is one of
        `artifact_types`, in ledger order: a narrow read, so a caller that needs one kind of
        record does not load the whole log."""
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, project_id)
            statement = (
                select(events)
                .where(
                    events.c["project_id"] == project_id,
                    events.c["kind"] == EventKind.ARTIFACT_PRODUCED.value,
                    events.c["payload"]["artifact_type"].astext.in_(list(artifact_types)),
                )
                .order_by(events.c["seq"])
            )
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(LedgerRepository.event_rows().to_event(dict(row)) for row in rows)

    async def latest_seq(self, project_id: UUID) -> int:
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, project_id)
            value = await conn.scalar(
                select(func.max(events.c["seq"])).where(events.c["project_id"] == project_id)
            )
        return int(value) if value is not None else 0

    async def _raw(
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
