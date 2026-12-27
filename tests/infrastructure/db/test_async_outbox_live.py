# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`AsyncOutbox` against a real PostgreSQL: disjoint claims, stale reclaim, duplicates."""

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest_asyncio

from vibey.infrastructure.bootstrap.repositories.async_outbox import AsyncOutbox
from vibey.infrastructure.bootstrap.repositories.outbox_table import OutboxTable
from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory


@pytest_asyncio.fixture
async def scratch(database_url: str) -> AsyncIterator[tuple[Any, str]]:
    engine = AsyncEngineFactory().create(database_url)
    name = f"outbox_{uuid4().hex}"
    table = OutboxTable().build(name, tracked=True)
    async with engine.begin() as conn:
        await conn.run_sync(table.metadata.create_all)
    try:
        yield engine.execution_options(isolation_level="AUTOCOMMIT"), name
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(table.metadata.drop_all)
        await engine.dispose()


async def test_concurrent_claims_are_disjoint(scratch: tuple[Any, str]) -> None:
    engine, name = scratch
    async with engine.connect() as one, engine.connect() as two:
        first = AsyncOutbox(one, table=name, track_claims=True)
        second = AsyncOutbox(two, table=name, track_claims=True)
        for number in range(20):
            assert await first.enqueue(f"k{number}", {"n": number})

        left, right = await asyncio.gather(first.claim_batch(10), second.claim_batch(10))

    keys = [m.idempotency_key for m in (*left, *right)]
    assert len(keys) == len(set(keys)) == 20
    assert {m.status for m in left} == {"sending"}


async def test_reclaim_returns_stale_rows_and_a_duplicate_is_refused(
    scratch: tuple[Any, str],
) -> None:
    engine, name = scratch
    async with engine.connect() as conn:
        outbox = AsyncOutbox(conn, table=name, track_claims=True)
        assert await outbox.enqueue("k", {"n": 1}) is True
        assert await outbox.enqueue("k", {"n": 2}) is False
        (claimed,) = await outbox.claim_batch(5)
        assert claimed.payload == {"n": 1}
        assert await outbox.claim_batch(5) == []

        assert await outbox.reclaim_stale(timedelta(hours=1)) == 0
        assert await outbox.reclaim_stale(timedelta(seconds=-1)) == 1
        (again,) = await outbox.claim_batch(5)
        await outbox.mark_failed(again.id, "boom", max_attempts=1)
        assert await outbox.claim_batch(5) == []
