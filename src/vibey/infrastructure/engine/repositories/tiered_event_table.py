# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `event` table as every ledger reader must see it (vibey#114, ADR-0138 condition 2.4):
the raw rows, plus the records that only a sealed segment still holds.

A segment is compressed, so no SQL can filter inside it. The records a reader would miss are
therefore decoded here and handed back to PostgreSQL as rows of the `event` type, unioned with
the table. A reader keeps its own statement and only selects from what `events` returns, so
text matching, ordering, grouping and counting are PostgreSQL's own for both halves.

Only a segment with a seq the raw table lacks is opened. While every row is raw, the cost is
one count per segment and the answer is the table itself. That check and the reader's
statement are two statements: a change that removes rows while readers run must give them one
snapshot.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import RowMapping, Select, column, exists, func, literal, literal_column, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.sql.expression import FromClause

from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.services.interfaces.ledger_segment_codec_interface import (
    LedgerSegmentCodecInterface,
)
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec


class TieredEventTable(TieredEventTableInterface):
    def __init__(
        self, *, codec: LedgerSegmentCodecInterface = LedgerSegmentCodec.segment_codec()
    ) -> None:
        tables = OrmTables()
        self._events = tables.table("event")
        self._segments = tables.table("ledger_segment")
        self._codec = codec

    async def events(self, conn: AsyncConnection, project_id: UUID | None) -> FromClause:
        held = (await conn.execute(self._short_of_raw_rows(project_id))).mappings().all()
        if not held:
            return self._events
        return self._union(project_id, [record for row in held for record in self._records(row)])

    def _short_of_raw_rows(self, project_id: UUID | None) -> Select[Any]:
        """The segments holding at least one seq the raw table does not."""
        events, segments = self._events, self._segments
        raw = (
            select(func.count())
            .select_from(events)
            .where(
                events.c["project_id"] == segments.c["project_id"],
                events.c["seq"].between(segments.c["first_seq"], segments.c["last_seq"]),
            )
            .scalar_subquery()
        )
        statement = select(segments).where(
            raw < segments.c["last_seq"] - segments.c["first_seq"] + 1
        )
        if project_id is not None:
            statement = statement.where(segments.c["project_id"] == project_id)
        return statement.order_by(segments.c["project_id"], segments.c["first_seq"])

    def _records(self, row: RowMapping) -> list[dict[str, Any]]:
        """One segment's records as the JSON `jsonb_populate_recordset` reads."""
        segment = PostgresLedgerSegmentStore.segment_of(dict(row))
        return [
            {
                **record,
                "event_id": str(record["event_id"]),
                "project_id": str(record["project_id"]),
                "job_id": None if record["job_id"] is None else str(record["job_id"]),
                "causation_id": (
                    None if record["causation_id"] is None else str(record["causation_id"])
                ),
                "correlation_id": str(record["correlation_id"]),
                "produced_at": record["produced_at"].isoformat(),
                "payload": json.loads(record["payload"]),
            }
            for record in self._codec.open(segment.project_id, segment)
        ]

    def _union(self, project_id: UUID | None, records: list[dict[str, Any]]) -> FromClause:
        events = self._events
        sealed = func.jsonb_populate_recordset(
            literal_column("NULL::event"), literal(records, JSONB)
        ).table_valued(*(column(each.name, each.type) for each in events.columns))
        raw = select(*events.columns)
        if project_id is not None:
            raw = raw.where(events.c["project_id"] == project_id)
        missing = select(*(sealed.c[each.name] for each in events.columns)).where(
            ~exists(
                select(literal(1))
                .select_from(events)
                .where(
                    events.c["project_id"] == sealed.c["project_id"],
                    events.c["seq"] == sealed.c["seq"],
                )
            )
        )
        return raw.union_all(missing).subquery("tiered_event")
