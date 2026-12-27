# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The ledger benchmark reads each project's ledger from PostgreSQL and writes nothing
(vibey#1521)."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID

import asyncpg

from scripts.ledger_codec_benchmark import PostgresCorpusReader
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)


async def test_each_project_is_one_corpus_in_seq_order(
    migrated_pool: asyncpg.Pool, project_id: UUID, database_url: str
) -> None:
    ledger = PostgresLedgerRepository(migrated_pool)
    for n in range(3):
        payload: dict[str, object] = {"n": n}
        await ledger.append(
            LedgerEventDraft(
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
        )

    corpora = await asyncio.to_thread(PostgresCorpusReader(database_url).read)

    assert corpora == [await ledger.all_for_project(project_id)]
