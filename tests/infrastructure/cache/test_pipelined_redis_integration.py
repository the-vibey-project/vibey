# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The pipelined client against a real Valkey or Redis server (VIBEY_TEST_CACHE_URL)."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncIterator

import pytest

from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache

pytestmark = pytest.mark.integration


@pytest.fixture
async def cache() -> AsyncIterator[PipelinedRedisCache]:
    url = os.environ.get("VIBEY_TEST_CACHE_URL")
    if not url:
        pytest.skip("VIBEY_TEST_CACHE_URL is not set")
    client = PipelinedRedisCache(url=url)
    yield client
    await client.close()


async def test_pttl_semantics_against_valkey(cache: PipelinedRedisCache) -> None:
    prefix = f"vibey-test:{uuid.uuid4().hex}"
    await cache.set(f"{prefix}:forever", "v")
    try:
        found = await cache.get_many_with_ttl([f"{prefix}:missing", f"{prefix}:forever"])
    finally:
        await cache.delete(f"{prefix}:forever")

    assert found == [(None, -2), ("v", -1)]


async def test_pipeline_round_trip_against_valkey(cache: PipelinedRedisCache) -> None:
    keys = [f"vibey-test:{uuid.uuid4().hex}" for _ in range(16)]
    for key in keys:
        await cache.set(key, key, ttl_seconds=30)
    try:
        found = await cache.get_many_with_ttl(keys)
    finally:
        for key in keys:
            await cache.delete(key)

    assert [value for value, _ in found] == keys
    assert all(0 < ttl <= 30_000 for _, ttl in found)
