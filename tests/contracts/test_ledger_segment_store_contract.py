# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The LedgerSegmentStore port's contract (vibey#776): sealed once, never replaced.

The in-memory fake and the PostgreSQL store (vibey#777) are held to it alike.
"""

import hashlib
from dataclasses import dataclass
from uuid import UUID

import pytest
import pytest_asyncio

from tests.contracts.conftest import NewProject
from tests.fakes.ledger_segments import FaultableLedgerSegmentStore
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.services.interfaces.ledger_segment_store_interface import (
    LedgerSegmentStoreInterface,
)
from vibey.domain.engine.models.ledger_segment_conflict import LedgerSegmentConflict
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)


@dataclass(frozen=True)
class SegmentStoreCase:
    store: LedgerSegmentStoreInterface
    project_id: UUID
    other_project_id: UUID


@pytest_asyncio.fixture
async def case(database: MigratedDatabase | None, new_project: NewProject) -> SegmentStoreCase:
    store = (
        FaultableLedgerSegmentStore() if database is None else PostgresLedgerSegmentStore(database)
    )
    return SegmentStoreCase(store, await new_project(), await new_project())


def _seal(
    project_id: UUID, first_seq: int, last_seq: int, data: bytes = b"sealed"
) -> LedgerSegment:
    return LedgerSegment.seal(
        project_id=project_id,
        first_seq=first_seq,
        last_seq=last_seq,
        codec="jsonl+zlib",
        data=data,
    )


async def test_a_sealed_segment_reads_back_bit_for_bit(case: SegmentStoreCase) -> None:
    segment = _seal(case.project_id, 1, 3)

    await case.store.put_segment(segment)

    (back,) = await case.store.segments_for_project(case.project_id)
    assert back.same_seal(segment) and back.data == segment.data


async def test_a_replayed_seal_is_a_no_op(case: SegmentStoreCase) -> None:
    segment = _seal(case.project_id, 1, 3)

    await case.store.put_segment(segment)
    await case.store.put_segment(segment)

    assert len(await case.store.segments_for_project(case.project_id)) == 1


async def test_an_overlapping_different_segment_is_refused_and_nothing_is_stored(
    case: SegmentStoreCase,
) -> None:
    first = _seal(case.project_id, 1, 5)
    await case.store.put_segment(first)

    for other in (_seal(case.project_id, 3, 8), _seal(case.project_id, 1, 5, b"other")):
        with pytest.raises(LedgerSegmentConflict):
            await case.store.put_segment(other)

    assert await case.store.segments_for_project(case.project_id) == (first,)


async def test_segments_are_read_by_overlap_in_seq_order(case: SegmentStoreCase) -> None:
    middle = _seal(case.project_id, 6, 10)
    first = _seal(case.project_id, 1, 5)
    last = _seal(case.project_id, 11, 12)
    for segment in (middle, first, last):
        await case.store.put_segment(segment)

    assert await case.store.segments(case.project_id, from_seq=4, to_seq=6) == (first, middle)
    assert await case.store.segments(case.project_id, from_seq=13, to_seq=20) == ()
    assert await case.store.segments_for_project(case.project_id) == (first, middle, last)


async def test_another_projects_segments_are_invisible(case: SegmentStoreCase) -> None:
    await case.store.put_segment(_seal(case.other_project_id, 1, 3))

    assert await case.store.segments_for_project(case.project_id) == ()
    assert await case.store.segments(case.project_id, from_seq=1, to_seq=3) == ()


async def test_a_segment_that_does_not_hash_to_its_digest_is_refused(
    case: SegmentStoreCase,
) -> None:
    broken = LedgerSegment(
        project_id=case.project_id,
        first_seq=1,
        last_seq=1,
        codec="jsonl+zlib",
        digest=hashlib.sha256(b"a").hexdigest(),
        data=b"b",
    )

    with pytest.raises(ValueError, match="does not hash to its digest"):
        await case.store.put_segment(broken)

    assert await case.store.segments_for_project(case.project_id) == ()
