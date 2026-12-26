# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger repository reads sealed segments under its raw rows (vibey#114), with no database."""

from dataclasses import asdict

from tests.fakes.ledger_segments import FaultableLedgerSegmentStore
from tests.fakes.orm import FakeOrm, FakeResult
from tests.infrastructure.orm.test_tiered_event_merger import CODEC, PROJECT, _event
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)

EVENTS = tuple(_event(seq) for seq in range(1, 5))


def _row(event: LedgerEvent) -> dict[str, object]:
    return {
        **asdict(event),
        "phase": event.phase.value,
        "kind": event.kind.value,
        "provenance": event.provenance.value,
        "payload": dict(event.payload),
    }


async def _repo_with_first_two_sealed() -> PostgresLedgerRepository:
    store = FaultableLedgerSegmentStore()
    await store.put_segment(CODEC.seal(PROJECT, EVENTS[:2]))
    orm = FakeOrm(FakeResult([_row(EVENTS[2]), _row(EVENTS[3])]))
    return PostgresLedgerRepository(orm, segments=store)  # type: ignore[arg-type]


async def test_range_merges_sealed_segments_under_raw_rows() -> None:
    repo = await _repo_with_first_two_sealed()

    assert await repo.range(PROJECT, from_seq=1, to_seq=4) == EVENTS


async def test_all_for_project_merges_sealed_segments_under_raw_rows() -> None:
    repo = await _repo_with_first_two_sealed()

    assert await repo.all_for_project(PROJECT) == EVENTS


async def test_without_a_segment_store_reads_raw_only() -> None:
    orm = FakeOrm(FakeResult([_row(EVENTS[2])]))
    repo = PostgresLedgerRepository(orm)  # type: ignore[arg-type]

    assert await repo.range(PROJECT, from_seq=1, to_seq=4) == (EVENTS[2],)
