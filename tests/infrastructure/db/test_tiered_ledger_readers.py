# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every ledger reader also reads sealed segments (vibey#114, ADR-0138 condition 2.4).

Nothing removes a ledger row, so none is removed here either. The project under test is given
its raw rows around a hole in `seq`, and the records of the hole exist only as a sealed
segment -- what a reader would see once rows are retired. A reference project holds the same
records, all raw: each reader must answer the two alike.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import asyncpg
import pytest

from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_condition import ReapCondition
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.domain.engine.services.reap_verdict import ReapVerdict
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.tier_record_error import TierRecordError
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.postgres_engine_dispatch_store import (
    PostgresEngineDispatchStore,
)
from vibey.infrastructure.engine.repositories.postgres_gate_notice_store import (
    PostgresGateNoticeStore,
)
from vibey.infrastructure.engine.repositories.postgres_job_failure_history import (
    PostgresJobFailureHistory,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_rotation_record import (
    PostgresLedgerRotationRecord,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_search_repository import (
    PostgresLedgerSearchRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.repositories.postgres_queue_reap_store import (
    PostgresQueueReapStore,
)
from vibey.infrastructure.engine.repositories.postgres_state_store import PostgresStateStore
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec

T0 = datetime(2026, 9, 18, 12, 0, tzinfo=UTC)
JOB = UUID("00000000-0000-0000-0000-0000000000a1")
GATE = UUID("00000000-0000-0000-0000-0000000000b2")
SEGMENT_DIGEST = "f" * 64
SIGHTING = {
    "object": "lease-1",
    "queue": "build",
    "condition": ReapCondition.HUNG_HANDLER.value,
    "measured": 2.0,
    "threshold": 1.0,
    "unit": "s",
    "action": ReapAction.SURFACE.value,
    "source": "broker",
    "episode": "",
}

# (kind, engine, job, payload): seq is the position, from 1.
RECORDS: tuple[tuple[EventKind, EngineId | None, UUID | None, dict[str, object]], ...] = (
    (EventKind.QUESTION_ASKED, None, None, {"text": "raw first"}),
    (EventKind.TURN_COMPLETED, EngineId.CLAUDELOOP, None, {"note": "raw second"}),
    (
        EventKind.ARTIFACT_PRODUCED,
        None,
        JOB,
        {"artifact_type": "spec", "artifact_id": "A1", "text": "100% SEALED ü", "n": 1.5},
    ),
    (EventKind.GATE_NOTIFIED, None, None, {"gate_id": str(GATE), "notice": 1}),
    (EventKind.JOB_FAILED, None, JOB, {"failure_class": "engine", "signature": "s1"}),
    (EventKind.ENGINE_DISPATCH_MEASURED, None, None, {"peak": 3}),
    (EventKind.ENGINE_SLOT_WAIT_STARTED, None, JOB, {"attempt": 1}),
    (EventKind.ENGINE_OVERFLOW_SELECTED, EngineId.CLAUDELOOP, JOB, {"cap": 2}),
    (EventKind.LEDGER_SEGMENT_SEALED, None, None, {"segment_digest": SEGMENT_DIGEST}),
    (EventKind.QUEUE_REAPED, None, None, SIGHTING),
    (EventKind.TURN_COMPLETED, EngineId.GPTOSSLOOP, JOB, {"note": "sealed turn"}),
    (EventKind.TURN_COMPLETED, EngineId.CLAUDELOOP, None, {"note": "raw last"}),
)
SEALED = range(3, 12)


def _draft(project_id: UUID, seq: int) -> LedgerEventDraft:
    kind, engine, job_id, payload = RECORDS[seq - 1]
    return LedgerEventDraft(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        kind=kind,
        engine_id=engine,
        job_id=job_id,
        causation_id=None,
        correlation_id=UUID(int=7),
        provenance=Provenance.TRUSTED,
        produced_at=T0 + timedelta(minutes=seq),
        payload=dict(payload),
        digest=Ledger.digest_event(payload),
    )


@dataclasses.dataclass(frozen=True)
class Tiers:
    """The reference project (all raw) and the split one (a hole held by a segment)."""

    reference: UUID
    split: UUID
    expected: tuple[LedgerEvent, ...]


async def _project(pool: MigratedDatabase, name: str) -> UUID:
    unique = f"{name}-{uuid4()}"
    found = await pool.fetchval(
        "INSERT INTO project (name, repo_path, config) VALUES ($1, $2, '{}') RETURNING id",
        unique,
        f"/repos/{unique}",
    )
    return UUID(str(found))


async def _build(pool: MigratedDatabase, owner: asyncpg.Pool, *, last_raw: bool = True) -> Tiers:
    ledger = PostgresLedgerRepository(pool)
    reference, split = await _project(pool, "reference"), await _project(pool, "split")
    whole = [await ledger.append(_draft(reference, seq)) for seq in range(1, len(RECORDS) + 1)]
    expected = tuple(
        dataclasses.replace(event, project_id=split, event_id=uuid4()) for event in whole
    )
    if not last_raw:
        expected = expected[: SEALED[-1]]
    for seq in range(1, SEALED[0]):
        await ledger.append(_draft(split, seq))
    if last_raw:
        # The counter skips the hole, so the next append lands after it.
        async with owner.acquire() as conn:
            await conn.execute(
                "UPDATE event_seq SET next_seq = $2 WHERE project_id = $1", split, SEALED[-1] + 1
            )
        await ledger.append(_draft(split, len(RECORDS)))
    held = [expected[seq - 1] for seq in SEALED]
    await PostgresLedgerSegmentStore(pool).put_segment(
        LedgerSegmentCodec.segment_codec().seal(split, held)
    )
    raw = {e.seq: e for e in await _raw(pool, split)}
    expected = tuple(raw.get(e.seq, e) for e in expected)
    return Tiers(reference, split, expected)


async def _raw(pool: MigratedDatabase, project_id: UUID) -> list[LedgerEvent]:
    """The raw rows as they are, read past every repository."""
    rows = await pool.fetch("SELECT * FROM event WHERE project_id = $1", project_id)
    return [LedgerRepository.event_rows().to_event(dict(row)) for row in rows]


@pytest.fixture
async def tiers(migrated_pool: MigratedDatabase, owner_pool: asyncpg.Pool) -> Tiers:
    return await _build(migrated_pool, owner_pool)


async def test_range_and_whole_ledger_reads_see_sealed_records(
    migrated_pool: MigratedDatabase, tiers: Tiers
) -> None:
    ledger = PostgresLedgerRepository(migrated_pool)

    assert await ledger.all_for_project(tiers.split) == tiers.expected
    assert await ledger.range(tiers.split, from_seq=4, to_seq=6) == tiers.expected[3:6]


async def test_the_narrow_read_by_kind_sees_sealed_artifacts(
    migrated_pool: MigratedDatabase, tiers: Tiers
) -> None:
    found = await PostgresLedgerRepository(migrated_pool).artifacts_of_type(tiers.split, ["spec"])

    assert found == (tiers.expected[2],)


async def test_latest_seq_counts_a_sealed_newest_record(
    migrated_pool: MigratedDatabase, owner_pool: asyncpg.Pool
) -> None:
    built = await _build(migrated_pool, owner_pool, last_raw=False)

    assert await PostgresLedgerRepository(migrated_pool).latest_seq(built.split) == SEALED[-1]


async def test_a_restatement_of_a_sealed_claim_is_not_appended_again(
    migrated_pool: MigratedDatabase, tiers: Tiers
) -> None:
    ledger = PostgresLedgerRepository(migrated_pool)

    again = await ledger.append(_draft(tiers.split, 3))

    assert again == tiers.expected[2]
    assert await ledger.all_for_project(tiers.split) == tiers.expected


@pytest.mark.parametrize(
    "query",
    [
        LedgerQuery(),
        LedgerQuery(limit=4),
        LedgerQuery(text="100% sealed ü"),
        LedgerQuery(text='"n": 1.5'),
        LedgerQuery(kinds=frozenset({EventKind.JOB_FAILED, EventKind.QUESTION_ASKED})),
        LedgerQuery(since=T0 + timedelta(minutes=4), until=T0 + timedelta(minutes=9)),
        LedgerQuery(digest=Ledger.digest_event({"note": "sealed turn"})),
    ],
)
async def test_search_answers_as_it_would_were_every_row_raw(
    migrated_pool: MigratedDatabase, tiers: Tiers, query: LedgerQuery
) -> None:
    search = PostgresLedgerSearchRepository(migrated_pool)

    raw = await search.search(tiers.reference, query)
    split = await search.search(tiers.split, query)

    assert [e.seq for e in split.events] == [e.seq for e in raw.events]
    assert [e.payload for e in split.events] == [e.payload for e in raw.events]
    assert split.truncated is raw.truncated
    assert split.events == tuple(tiers.expected[e.seq - 1] for e in raw.events)


async def test_search_by_id_and_across_projects_finds_sealed_records(
    migrated_pool: MigratedDatabase, tiers: Tiers
) -> None:
    search = PostgresLedgerSearchRepository(migrated_pool)
    sealed = tiers.expected[4]

    one = await search.search(tiers.split, LedgerQuery(event_id=sealed.event_id))
    every = await search.search_all(LedgerQuery(kinds=frozenset({EventKind.JOB_FAILED})))

    assert one.events == (sealed,)
    assert {e.project_id for e in every.events} >= {tiers.reference, tiers.split}
    assert sealed in every.events


async def test_the_gate_notice_store_sees_a_sealed_notice(
    migrated_pool: MigratedDatabase, tiers: Tiers
) -> None:
    store = PostgresGateNoticeStore(migrated_pool)

    assert await store.recorded(tiers.split) == {GATE: frozenset({1})}


async def test_job_failures_see_a_sealed_failure(
    migrated_pool: MigratedDatabase, tiers: Tiers
) -> None:
    job = _Job(tiers.split)

    found = await PostgresJobFailureHistory(migrated_pool).recent(job, limit=3)  # type: ignore[arg-type]

    assert [signature.digest for signature in found] == ["s1"]


async def test_the_dispatch_store_counts_sealed_records(
    migrated_pool: MigratedDatabase, tiers: Tiers
) -> None:
    store = PostgresEngineDispatchStore(migrated_pool)

    assert await store.latest_measurement(tiers.split) == {"peak": 3}
    assert await store.paid_overflow_count(tiers.split, since=T0) == 1
    assert await store.slot_wait_started(tiers.split, JOB, 1) == T0 + timedelta(minutes=7)
    sessions = await store.local_sessions(
        tiers.split, [EngineId.GPTOSSLOOP], since=T0, until=T0 + timedelta(days=1)
    )
    assert [s.started_at for s in sessions] == [T0 + timedelta(minutes=11)]


async def test_rotation_sees_a_sealed_record_of_its_own_seal(
    migrated_pool: MigratedDatabase, tiers: Tiers
) -> None:
    record = PostgresLedgerRotationRecord(migrated_pool, PostgresLedgerRepository(migrated_pool))

    assert await record.sealed_recorded(tiers.split, SEGMENT_DIGEST) is True


async def test_the_queue_reaper_sees_a_sealed_sighting(
    migrated_pool: MigratedDatabase, owner_pool: asyncpg.Pool
) -> None:
    # A sighting is keyed across projects, so this one gets a subject no raw row names.
    project = await _project(migrated_pool, "reaped")
    donor = await _project(migrated_pool, "donor")
    payload: dict[str, object] = {**SIGHTING, "object": f"lease-{uuid4()}"}
    written = await PostgresLedgerRepository(migrated_pool).append(_draft(donor, 1))
    sealed = dataclasses.replace(
        written,
        project_id=project,
        event_id=uuid4(),
        kind=EventKind.QUEUE_REAPED,
        payload=payload,
        digest=Ledger.digest_event(payload),
    )
    await PostgresLedgerSegmentStore(migrated_pool).put_segment(
        LedgerSegmentCodec.segment_codec().seal(project, [sealed])
    )
    async with owner_pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO event_seq (project_id, next_seq) VALUES ($1, 2) "
            "ON CONFLICT (project_id) DO UPDATE SET next_seq = 2",
            project,
        )
    store = PostgresQueueReapStore(migrated_pool)
    verdict = ReapVerdict.from_payload(payload)

    opened = [(p, v) for p, v in await store.open_sightings() if v.subject == verdict.subject]
    assert opened == [(project, verdict)]
    assert await store.record_cleared(project, verdict) is True
    assert await store.record_cleared(project, verdict) is False


async def test_the_state_export_holds_the_whole_ledger(database_url: str, tiers: Tiers) -> None:
    snapshot = await PostgresStateStore(database_url).snapshot()

    rows = {
        row["seq"]: row
        for row in snapshot.tables["event"].values()
        if row["project_id"] == str(tiers.split)
    }
    assert sorted(rows) == [e.seq for e in tiers.expected]
    assert [rows[seq]["payload"] for seq in sorted(rows)] == [
        json.loads(json.dumps(e.payload)) for e in tiers.expected
    ]


async def test_a_needed_segment_that_will_not_open_fails_the_read(
    migrated_pool: MigratedDatabase, tiers: Tiers, owner_pool: asyncpg.Pool
) -> None:
    other = await _project(migrated_pool, "broken")
    await PostgresLedgerSegmentStore(migrated_pool).put_segment(
        LedgerSegmentCodec(name="from-the-future").seal(
            other, [dataclasses.replace(tiers.expected[0], project_id=other)]
        )
    )

    with pytest.raises(TierRecordError, match="from-the-future"):
        await PostgresLedgerSearchRepository(migrated_pool).search(other, LedgerQuery())


@dataclasses.dataclass(frozen=True)
class _Job:
    project_id: UUID
    id: UUID = JOB
