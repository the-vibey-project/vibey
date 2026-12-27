# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The no-loss gate's range digest over a tiered read equals the untiered one (vibey#1518).

Two projects on PostgreSQL hold the same events. One keeps every record as a raw row. The
other holds its oldest records only as sealed segments, and its raw rows start after them,
so a read that did not open the segments would come back short. That state is built by
starting the second project's `seq` counter past the sealed prefix: nothing is deleted.

There is no separate archive form yet (ADR-0122, ADR-0123, both proposed), so the oldest
and the middle records are two segments of the one codec.
"""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

import asyncpg

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.gate_rule import GateRule
from vibey.domain.engine.models.handoff_brief import HandoffBrief
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.violation import Violation
from vibey.domain.engine.services.budget_ledger import BudgetLedger
from vibey.domain.engine.services.interfaces.ledger_segment_interface import LedgerSegmentInterface
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_ref import LedgerRef
from vibey.domain.engine.services.noloss import Noloss
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec

CODEC = LedgerSegmentCodec.segment_codec()
TOTAL = 12
ARCHIVED = 4
SEALED = 8


class _LosesTheMiddleSegment(PostgresLedgerSegmentStore):
    async def segments_for_project(self, project_id: UUID) -> tuple[LedgerSegmentInterface, ...]:
        return (await super().segments_for_project(project_id))[:1]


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
        produced_at=datetime(2026, 9, 22, 12, n, tzinfo=UTC),
        payload=payload,
        digest=Ledger.digest_event(payload),
    )


async def _twins(pool: asyncpg.Pool, plain_id: UUID) -> tuple[tuple[LedgerEvent, ...], UUID]:
    """The untiered ledger, and the id of the project holding the same one tiered."""
    plain = PostgresLedgerRepository(pool)
    for n in range(1, TOTAL + 1):
        await plain.append(_draft(plain_id, n))
    untiered = await plain.all_for_project(plain_id)
    async with pool.acquire() as conn:
        tiered_id = UUID(
            str(
                await conn.fetchval(
                    "INSERT INTO project (name, repo_path, config) "
                    "VALUES ('tiered', '/tmp/tiered', '{}') RETURNING id"
                )
            )
        )
        await conn.execute(
            "INSERT INTO event_seq (project_id, next_seq) VALUES ($1, $2)", tiered_id, SEALED + 1
        )
    store = PostgresLedgerSegmentStore(pool)
    for start, end in ((0, ARCHIVED), (ARCHIVED, SEALED)):
        window = [replace(event, project_id=tiered_id) for event in untiered[start:end]]
        await store.put_segment(CODEC.seal(tiered_id, window))
    for n in range(SEALED + 1, TOTAL + 1):
        await plain.append(_draft(tiered_id, n))
    return untiered, tiered_id


def _as_untiered(
    tiered: tuple[LedgerEvent, ...], untiered: tuple[LedgerEvent, ...]
) -> tuple[LedgerEvent, ...]:
    """`tiered` with the three ids the twin project could not share."""
    by_seq = {event.seq: event for event in untiered}
    return tuple(
        replace(
            event,
            project_id=by_seq[event.seq].project_id,
            event_id=by_seq[event.seq].event_id,
            correlation_id=by_seq[event.seq].correlation_id,
        )
        for event in tiered
    )


def _range_violations(
    ledger: tuple[LedgerEvent, ...], untiered: tuple[LedgerEvent, ...]
) -> tuple[Violation, ...]:
    ref = LedgerRef(
        uri="handoff/ledger.jsonl",
        from_seq=untiered[0].seq,
        to_seq=untiered[-1].seq,
        event_count=len(untiered),
        digest=Ledger.digest_range(untiered),
    )
    brief = HandoffBrief(
        objective="o",
        constraints=(),
        decisions=(),
        assumptions=(),
        done=(),
        remaining=(),
        open_questions=(),
        open_findings=(),
        artifacts=(),
        invariants=(),
        style_rules=(),
        next_action="keep going",
    )
    result = Noloss.verify(
        ledger=ledger,
        brief=brief,
        ref=ref,
        budget=BudgetLedger(turns_spent=0, dollars_spent=0.0, max_turns=None, max_dollars=None),
    )
    return tuple(v for v in result.violations if v.rule is GateRule.R6_RANGE)


async def test_a_read_across_segments_and_raw_rows_is_the_untiered_read(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    untiered, tiered_id = await _twins(migrated_pool, project_id)
    raw = await migrated_pool.fetch(
        "SELECT seq FROM event WHERE project_id = $1 ORDER BY seq", tiered_id
    )
    assert [row["seq"] for row in raw] == [9, 10, 11, 12]
    repository = PostgresLedgerRepository(
        migrated_pool, segments=PostgresLedgerSegmentStore(migrated_pool)
    )

    whole = await repository.all_for_project(tiered_id)
    across = await repository.range(tiered_id, from_seq=3, to_seq=10)

    assert _as_untiered(whole, untiered) == untiered
    assert _as_untiered(across, untiered) == untiered[2:10]
    assert Ledger.digest_range(whole) == Ledger.digest_range(untiered)
    assert Ledger.digest_range(across) == Ledger.digest_range(untiered[2:10])
    assert _range_violations(whole, untiered) == ()
    assert _range_violations(across, untiered[2:10]) == ()


async def test_r6_refuses_a_tiered_read_that_lost_a_segment(
    migrated_pool: asyncpg.Pool, project_id: UUID
) -> None:
    untiered, tiered_id = await _twins(migrated_pool, project_id)
    repository = PostgresLedgerRepository(
        migrated_pool, segments=_LosesTheMiddleSegment(migrated_pool)
    )

    short = await repository.all_for_project(tiered_id)

    assert [e.seq for e in short] == [1, 2, 3, 4, 9, 10, 11, 12]
    assert "range digest mismatch" in {v.detail for v in _range_violations(short, untiered)}
