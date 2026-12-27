# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A tiered ledger reads exactly as the untiered one, on PostgreSQL (vibey#114)."""

from datetime import UTC, datetime
from uuid import UUID

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec

CODEC = LedgerSegmentCodec.segment_codec()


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


async def test_a_tiered_ledger_reads_exactly_as_the_untiered_one(
    orm: PostgresOrmInterface, orm_project_id: UUID
) -> None:
    plain = PostgresLedgerRepository(orm)
    for n in range(6):
        await plain.append(_draft(orm_project_id, n))
    untiered = await plain.all_for_project(orm_project_id)
    store = PostgresLedgerSegmentStore(orm)
    await store.put_segment(CODEC.seal(orm_project_id, untiered[:3]))
    tiered = PostgresLedgerRepository(orm, segments=store)

    whole = await tiered.all_for_project(orm_project_id)

    assert whole == untiered
    assert Ledger.digest_range(whole) == Ledger.digest_range(untiered)
    assert await tiered.range(orm_project_id, from_seq=2, to_seq=5) == untiered[1:5]
