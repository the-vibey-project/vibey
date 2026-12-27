# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The segment store's statements, read off the seam (no database, #777)."""

import dataclasses
import hashlib
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.domain.engine.models.ledger_segment_conflict import LedgerSegmentConflict
from vibey.domain.engine.models.segment_manifest import SegmentManifest
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.infrastructure.engine.repositories.interfaces.postgres_ledger_segment_store_interface import (
    PostgresLedgerSegmentStoreInterface,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)

_PROJECT = uuid4()


def _seal(first_seq: int, last_seq: int, data: bytes = b"sealed") -> LedgerSegment:
    return LedgerSegment.seal(
        project_id=_PROJECT, first_seq=first_seq, last_seq=last_seq, codec="jsonl+zlib", data=data
    )


_SEGMENT = _seal(1, 3)


def _row(segment: LedgerSegment) -> dict[str, object]:
    columns = dataclasses.asdict(segment)
    manifest = columns.pop("manifest")
    names = [field.name for field in dataclasses.fields(SegmentManifest)]
    return {**columns, **(manifest or dict.fromkeys(names))}


def test_the_store_is_its_declared_seam() -> None:
    store = PostgresLedgerSegmentStore(FakeOrm())

    assert isinstance(store, PostgresLedgerSegmentStoreInterface)
    assert isinstance(store, LedgerSegmentStoreInterface)


async def test_a_new_seal_reads_overlaps_then_inserts_then_rereads() -> None:
    orm = FakeOrm(FakeResult(), FakeResult(), FakeResult([_row(_SEGMENT)]))

    await PostgresLedgerSegmentStore(orm).put_segment(_SEGMENT)

    assert len(orm.connection.statements) == 3
    insert = str(
        orm.connection.statements[1].compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
    )
    assert "ON CONFLICT (project_id, first_seq) DO NOTHING" in insert


async def test_a_replay_found_by_the_overlap_read_writes_nothing() -> None:
    orm = FakeOrm(FakeResult([_row(_SEGMENT)]))

    await PostgresLedgerSegmentStore(orm).put_segment(_SEGMENT)

    assert len(orm.connection.statements) == 1


async def test_an_overlapping_different_seal_is_a_conflict() -> None:
    orm = FakeOrm(FakeResult([_row(_seal(2, 5, b"x"))]))

    with pytest.raises(LedgerSegmentConflict):
        await PostgresLedgerSegmentStore(orm).put_segment(_SEGMENT)

    assert len(orm.connection.statements) == 1


async def test_a_different_seal_stored_concurrently_is_a_conflict() -> None:
    other = dataclasses.replace(
        _SEGMENT, digest=hashlib.sha256(b"other").hexdigest(), data=b"other"
    )
    orm = FakeOrm(FakeResult(), FakeResult(), FakeResult([_row(other)]))

    with pytest.raises(LedgerSegmentConflict):
        await PostgresLedgerSegmentStore(orm).put_segment(_SEGMENT)


async def test_a_segment_that_does_not_hash_is_refused_before_any_statement() -> None:
    orm = FakeOrm()

    with pytest.raises(ValueError, match="does not hash to its digest"):
        await PostgresLedgerSegmentStore(orm).put_segment(
            dataclasses.replace(_SEGMENT, data=b"rotted")
        )

    assert orm.connection.statements == []


async def test_rows_map_back_to_segments_in_order() -> None:
    later = _seal(4, 9)
    stored = [{**_row(_SEGMENT), "data": memoryview(_SEGMENT.data)}, _row(later)]

    ranged = await PostgresLedgerSegmentStore(FakeOrm(FakeResult(stored))).segments(
        _PROJECT, from_seq=1, to_seq=9
    )
    every = await PostgresLedgerSegmentStore(FakeOrm(FakeResult(stored))).segments_for_project(
        _PROJECT
    )

    assert ranged == every == (_SEGMENT, later)
    assert type(ranged[0].data) is bytes


async def test_a_manifest_is_written_and_read_back() -> None:
    manifest = SegmentManifest("p" * 64, 12, "a" * 64, "b" * 64, "scheme/v1", ((1, "d" * 64),))
    segment = dataclasses.replace(_seal(1, 1), manifest=manifest)
    row = {**_row(segment), "event_digests": [[1, "d" * 64]]}
    orm = FakeOrm(FakeResult(), FakeResult(), FakeResult([row]))

    await PostgresLedgerSegmentStore(orm).put_segment(segment)
    inserted = orm.connection.statements[1].compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
    (back,) = await PostgresLedgerSegmentStore(FakeOrm(FakeResult([row]))).segments_for_project(
        _PROJECT
    )

    assert inserted.params["end_link"] == "b" * 64
    assert inserted.params["event_digests"] == [[1, "d" * 64]]
    assert back == segment
