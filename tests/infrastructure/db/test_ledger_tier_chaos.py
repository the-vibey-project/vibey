# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sealing while writers append, on real PostgreSQL, loses nothing and keeps `seq` gapless
(vibey#1519).

The transition is stage one of ADR-0123 (proposed): a window of raw rows gains a verified
segment copy and no row is removed. Because the raw rows stay, a tiered read alone could
pass with empty segments, so the segments are also checked on their own: they plus the
rows newer than them must be the whole ledger. The interleaving is forced by events, not
by sleeps, and two sealers race while some seals die between steps.
"""

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

import asyncpg
import pytest

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.domain.engine.services.ledger_window_plan import LedgerWindowPlan
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec
from vibey.infrastructure.engine.services.ledger_window_sealer import LedgerWindowSealer
from vibey.infrastructure.engine.services.tiered_event_merger import TieredEventMerger

WRITERS = 6
BEFORE_SEALING = 10
AFTER_SEALING = 20
OVERLAP = 12
TOTAL = WRITERS * (BEFORE_SEALING + AFTER_SEALING)
PLAN = LedgerWindowPlan(window=8)
STANDARD_N = 5


class _Killed(Exception):
    """The sealing worker dies here."""


class _ChaosStore(PostgresLedgerSegmentStore):
    """Holds the first seal open until appends land behind it, and kills one seal before
    its write and another after it."""

    def __init__(self, pool: asyncpg.Pool) -> None:
        super().__init__(pool)
        self.sealing = asyncio.Event()
        self.appended_meanwhile = asyncio.Event()
        self.die_before = {PLAN.window + 1}
        self.die_after = {2 * PLAN.window + 1}

    async def put_segment(self, segment: LedgerSegmentInterface) -> None:
        self.sealing.set()
        await self.appended_meanwhile.wait()
        if segment.first_seq in self.die_before:
            self.die_before.discard(segment.first_seq)
            raise _Killed
        await super().put_segment(segment)
        if segment.first_seq in self.die_after:
            self.die_after.discard(segment.first_seq)
            raise _Killed


class _DropsARecord(LedgerSegmentCodec):
    """The mutation the chaos run must catch: a transition that loses an event."""

    def seal(
        self, project_id: UUID, events: Sequence[LedgerEvent], *, prev_link: str | None = None
    ) -> LedgerSegment:
        return super().seal(project_id, events[:-1], prev_link=prev_link)


def _draft(project_id: UUID, n: int) -> LedgerEventDraft:
    payload: dict[str, object] = {"n": n}
    return LedgerEventDraft(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind=EventKind.TURN_COMPLETED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=project_id,
        provenance=Provenance.AGENT,
        produced_at=datetime(2026, 9, 22, 12, 0, tzinfo=UTC),
        payload=payload,
        digest=Ledger.digest_event(payload),
    )


async def test_sealing_under_concurrent_appends_loses_nothing(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    ledger = PostgresLedgerRepository(migrated_pool)
    store = _ChaosStore(migrated_pool)
    sealer = LedgerWindowSealer(ledger, store)
    written: list[LedgerEvent] = []
    halfway = asyncio.Semaphore(0)
    finished = asyncio.Event()
    overlapped = 0
    kills = 0

    async def write(writer: int) -> None:
        nonlocal overlapped
        for n in range(BEFORE_SEALING):
            written.append(await ledger.append(_draft(project_id, writer * 100 + n)))
        halfway.release()
        await store.sealing.wait()
        for n in range(BEFORE_SEALING, BEFORE_SEALING + AFTER_SEALING):
            written.append(await ledger.append(_draft(project_id, writer * 100 + n)))
            overlapped += 1
            if overlapped == OVERLAP:
                store.appended_meanwhile.set()

    async def seal_due() -> None:
        nonlocal kills
        latest = await ledger.latest_seq(project_id)
        for first, last in PLAN.due(latest, standard_n=STANDARD_N):
            try:
                await sealer.seal(project_id, first_seq=first, last_seq=last)
            except _Killed:
                kills += 1
                return

    async def rotate() -> None:
        while not finished.is_set():
            await seal_due()
            await asyncio.sleep(0)

    async def writers() -> None:
        await asyncio.gather(*(write(writer) for writer in range(WRITERS)))
        finished.set()

    async def rotators() -> None:
        for _ in range(WRITERS):
            await halfway.acquire()
        await asyncio.gather(rotate(), rotate())

    async with asyncio.timeout(60):
        await asyncio.gather(writers(), rotators())
    await seal_due()  # the retried run, after every writer has stopped

    expected = tuple(sorted(written, key=lambda event: event.seq))
    tiered = await PostgresLedgerRepository(migrated_pool, segments=store).all_for_project(
        project_id
    )
    held = await store.segments_for_project(project_id)
    sealed_through = held[-1].last_seq
    from_segments = TieredEventMerger(LedgerRepository.event_rows()).merge(
        project_id,
        [event for event in expected if event.seq > sealed_through],
        held,
        from_seq=1,
        to_seq=TOTAL,
    )

    assert overlapped >= OVERLAP
    assert kills == 2
    assert [event.seq for event in expected] == list(range(1, TOTAL + 1))
    assert tuple((s.first_seq, s.last_seq) for s in held) == PLAN.due(TOTAL, standard_n=STANDARD_N)
    assert tiered == from_segments == expected
    assert Ledger.digest_range(tiered) == Ledger.digest_range(expected)
    assert Ledger.digest_range(from_segments) == Ledger.digest_range(expected)


async def test_a_transition_that_drops_a_record_is_refused(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    ledger = PostgresLedgerRepository(migrated_pool)
    for n in range(PLAN.window):
        await ledger.append(_draft(project_id, n))
    sealer = LedgerWindowSealer(
        ledger, PostgresLedgerSegmentStore(migrated_pool), codec=_DropsARecord()
    )

    with pytest.raises(TierRecordError, match="did not read back"):
        await sealer.seal(project_id, first_seq=1, last_seq=PLAN.window)

    assert len(await ledger.all_for_project(project_id)) == PLAN.window
