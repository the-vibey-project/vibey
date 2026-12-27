# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The PostgreSQL home of sealed ledger segments (vibey#114): one row per segment in
`ledger_segment` (migration 0026), append-only by trigger. Rotation decides what is sealed; the
ledger readers read it back."""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.dialects import postgresql

from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.domain.engine.models.ledger_segment_conflict import LedgerSegmentConflict
from vibey.domain.engine.models.segment_manifest import SegmentManifest
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_segment_store_interface import (
    PostgresLedgerSegmentStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables


class PostgresLedgerSegmentStore(PostgresLedgerSegmentStoreInterface, LedgerSegmentStoreInterface):
    def __init__(self, orm: PostgresOrmInterface) -> None:
        self._orm = orm
        self._segments = OrmTables().table("ledger_segment")

    # Overlapping *different* ranges written at once are not serialised here: rotation runs
    # once per project, and two verified copies of the same append-only rows read the same.
    async def put_segment(self, segment: LedgerSegmentInterface) -> None:
        if not segment.intact:
            raise ValueError(
                f"ledger segment {segment.project_id}:{segment.first_seq}-{segment.last_seq} "
                "does not hash to its digest; refusing to store it"
            )
        table = self._segments
        async with self._orm.transaction() as conn:
            overlapping = self._overlapping(segment.project_id, segment.first_seq, segment.last_seq)
            for row in (await conn.execute(overlapping)).mappings().all():
                if self.segment_of(row).same_seal(segment):
                    return
                raise self._conflict(segment)
            await conn.execute(
                postgresql.insert(table)
                .values(
                    project_id=segment.project_id,
                    first_seq=segment.first_seq,
                    last_seq=segment.last_seq,
                    codec=segment.codec,
                    digest=segment.digest,
                    data=segment.data,
                    **self._manifest_values(segment.manifest),
                )
                .on_conflict_do_nothing(
                    index_elements=[table.c["project_id"], table.c["first_seq"]]
                )
            )
            # A concurrent writer may have stored a different seal at this first_seq between
            # the read and the insert; the raise rolls this transaction back.
            stored = (
                (
                    await conn.execute(
                        select(table).where(
                            table.c["project_id"] == segment.project_id,
                            table.c["first_seq"] == segment.first_seq,
                        )
                    )
                )
                .mappings()
                .one()
            )
            if not self.segment_of(stored).same_seal(segment):
                raise self._conflict(segment)

    async def segments(
        self, project_id: UUID, *, from_seq: int, to_seq: int
    ) -> tuple[LedgerSegmentInterface, ...]:
        return await self._read(self._overlapping(project_id, from_seq, to_seq))

    async def segments_for_project(self, project_id: UUID) -> tuple[LedgerSegmentInterface, ...]:
        table = self._segments
        return await self._read(
            select(table).where(table.c["project_id"] == project_id).order_by(table.c["first_seq"])
        )

    async def _read(
        self, statement: Select[tuple[object, ...]]
    ) -> tuple[LedgerSegmentInterface, ...]:
        async with self._orm.connect() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(self.segment_of(row) for row in rows)

    def _overlapping(
        self, project_id: UUID, from_seq: int, to_seq: int
    ) -> Select[tuple[object, ...]]:
        table = self._segments
        return (
            select(table)
            .where(
                table.c["project_id"] == project_id,
                table.c["first_seq"] <= to_seq,
                table.c["last_seq"] >= from_seq,
            )
            .order_by(table.c["first_seq"])
        )

    @staticmethod
    def _conflict(segment: LedgerSegmentInterface) -> LedgerSegmentConflict:
        return LedgerSegmentConflict(segment.project_id, segment.first_seq, segment.last_seq)

    @staticmethod
    def segment_of(row: Mapping[str, Any]) -> LedgerSegment:
        """One `ledger_segment` row as the segment it stores."""
        return LedgerSegment(
            project_id=row["project_id"],
            first_seq=row["first_seq"],
            last_seq=row["last_seq"],
            codec=row["codec"],
            digest=row["digest"],
            data=bytes(row["data"]),
            manifest=PostgresLedgerSegmentStore._manifest(row),
        )

    @staticmethod
    def _manifest_values(manifest: SegmentManifest | None) -> dict[str, object]:
        if manifest is None:
            return {}
        return {
            "plaintext_digest": manifest.plaintext_digest,
            "plaintext_bytes": manifest.plaintext_bytes,
            "prev_link": manifest.prev_link,
            "end_link": manifest.end_link,
            "chain_scheme": manifest.chain_scheme,
            "event_digests": [list(pair) for pair in manifest.event_digests],
        }

    @staticmethod
    def _manifest(row: Mapping[str, Any]) -> SegmentManifest | None:
        if row["prev_link"] is None:
            return None
        return SegmentManifest(
            plaintext_digest=row["plaintext_digest"],
            plaintext_bytes=row["plaintext_bytes"],
            prev_link=row["prev_link"],
            end_link=row["end_link"],
            chain_scheme=row["chain_scheme"],
            event_digests=tuple((seq, digest) for seq, digest in row["event_digests"]),
        )
