# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The pipelined Valkey client against the in-memory RESP peer: no server, no port."""

from __future__ import annotations

import asyncio

import pytest

from tests.fakes.sockets import InMemoryRedis
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.infrastructure.engine.models.redis_error import RedisError
from vibey.infrastructure.engine.services.asyncio_stream_connector import AsyncioStreamConnector
from vibey.infrastructure.engine.services.interfaces.pipelined_redis_cache_interface import (
    PipelinedRedisCacheInterface,
)
from vibey.infrastructure.engine.services.interfaces.stream_connector_interface import (
    StreamConnectorInterface,
)
from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache

URL = "redis://:pw@cache:6380/3"


def _cache(server: InMemoryRedis, url: str = URL, timeout: float = 5.0) -> PipelinedRedisCache:
    return PipelinedRedisCache(url=url, timeout=timeout, connector=server.stream_connector())


def _verbs(server: InMemoryRedis) -> list[str]:
    return [command[0] for command in server.commands]


async def test_one_connection_serves_many_calls_and_authenticates_once() -> None:
    server = InMemoryRedis(password="pw")
    cache = _cache(server)

    results = await asyncio.gather(*(cache.get("k") for _ in range(10)))

    assert results == [None] * 10
    assert server.opened == [("cache", 6380)]
    assert _verbs(server) == ["AUTH", "SELECT"] + ["GET"] * 10
    assert server.selected_db == 3
    await cache.close()


async def test_a_url_without_password_or_db_sends_no_handshake() -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache")

    assert await cache.get("k") is None

    assert server.opened == [("cache", 6379)]
    assert _verbs(server) == ["GET"]


async def test_get_many_with_ttl_pipelines_get_and_pttl() -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache")
    await cache.set("a", "1")
    await cache.set("c", "3", ttl_seconds=60)
    server.commands.clear()

    found = await cache.get_many_with_ttl(["a", "b", "c"])

    assert found[:2] == [("1", -1), (None, -2)]
    assert found[2][0] == "3"
    assert 0 < found[2][1] <= 60_000
    assert server.commands == [
        ["GET", "a"],
        ["PTTL", "a"],
        ["GET", "b"],
        ["PTTL", "b"],
        ["GET", "c"],
        ["PTTL", "c"],
    ]


async def test_no_keys_sends_nothing() -> None:
    server = InMemoryRedis()

    assert await _cache(server).get_many_with_ttl([]) == []

    assert server.opened == []


async def test_pttl_reports_missing_and_persistent_keys() -> None:
    now = [100.0]
    server = InMemoryRedis(clock=lambda: now[0])
    cache = _cache(server, "redis://cache")
    await cache.set("forever", "v")
    await cache.set("brief", "v", ttl_seconds=10)

    now[0] += 4
    assert await cache.get_many_with_ttl(["forever", "brief"]) == [("v", -1), ("v", 6000)]

    now[0] += 6
    assert await cache.get_many_with_ttl(["brief", "forever"]) == [(None, -2), ("v", -1)]


async def test_set_without_ttl_clears_an_earlier_expiry() -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache")
    await cache.set("k", "v", ttl_seconds=10)

    await cache.set("k", "w")

    assert await cache.get_many_with_ttl(["k"]) == [("w", -1)]


async def test_an_error_reply_is_raised_after_the_pipeline_is_drained() -> None:
    server = InMemoryRedis()
    server.wrong_type.add("list")
    cache = _cache(server, "redis://cache")
    await cache.set("after", "v")

    with pytest.raises(RedisError, match="WRONGTYPE"):
        await cache.get_many_with_ttl(["list", "after"])

    assert server.commands[-2:] == [["GET", "after"], ["PTTL", "after"]]
    assert await cache.get("after") == "v"
    assert len(server.opened) == 1


async def test_a_dropped_connection_reopens_on_the_next_call() -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache")
    await cache.set("k", "v")
    server.hang_up_next()

    with pytest.raises(RedisError, match="redis pipeline failed"):
        await cache.get("k")

    assert await cache.get("k") == "v"
    assert len(server.opened) == 2


@pytest.mark.parametrize(
    "reply",
    [b"?surprise\r\n", b":not-a-number\r\n", b"$2\r\n\xff\xfe\r\n"],
    ids=["unknown-kind", "bad-integer", "not-utf8"],
)
async def test_an_unparseable_reply_closes_the_connection(reply: bytes) -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache")
    server.reply_next(reply)

    with pytest.raises(RedisError, match="redis pipeline failed"):
        await cache.get("k")

    assert await cache.get("k") is None
    assert len(server.opened) == 2


async def test_a_silent_server_times_out_and_the_connection_is_replaced() -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache", timeout=0.05)
    server.reply_next(b"")

    with pytest.raises(RedisError, match="redis pipeline failed"):
        await cache.get("k")

    assert await cache.get("k") is None
    assert len(server.opened) == 2


async def test_a_cancelled_call_never_leaves_its_replies_for_the_next_one() -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache")
    await cache.set("k", "v")
    server.reply_next(b"")
    waiting = asyncio.create_task(cache.get("other"))
    while ["GET", "other"] not in server.commands:
        await asyncio.sleep(0.001)

    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting

    assert await cache.get("k") == "v"
    assert len(server.opened) == 2


async def test_a_refused_password_is_raised_and_the_connection_is_not_kept() -> None:
    server = InMemoryRedis(password="right")
    cache = _cache(server, "redis://:wrong@cache")

    for _ in range(2):
        with pytest.raises(RedisError, match="invalid password"):
            await cache.get("k")

    assert len(server.opened) == 2


async def test_a_server_that_refuses_the_connection_is_a_redis_error() -> None:
    server = InMemoryRedis(refuse=ConnectionRefusedError("refused"))

    with pytest.raises(RedisError, match="refused"):
        await _cache(server).get("k")


async def test_url_and_timeout_are_validated() -> None:
    with pytest.raises(ValueError, match="cache url must be a redis:// URL with a host"):
        PipelinedRedisCache(url="http://cache")
    with pytest.raises(ValueError, match="timeout must be positive"):
        PipelinedRedisCache(url="redis://cache", timeout=0)


async def test_set_with_ttl_and_delete() -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache")

    await cache.set("k", "v", ttl_seconds=60)
    assert await cache.get("k") == "v"
    await cache.delete("k")
    await cache.delete("k")

    assert await cache.get("k") is None
    assert server.commands[0] == ["SET", "k", "v", "EX", "60"]


async def test_close_is_idempotent() -> None:
    server = InMemoryRedis()
    cache = _cache(server, "redis://cache")
    await cache.close()
    await cache.get("k")

    await cache.close()
    await cache.close()

    assert await cache.get("k") is None
    assert len(server.opened) == 2


def test_the_client_satisfies_the_cache_port() -> None:
    cache = PipelinedRedisCache(url="redis://cache")

    assert isinstance(cache, CachePortInterface)
    assert isinstance(cache, PipelinedRedisCacheInterface)
    assert isinstance(AsyncioStreamConnector(), StreamConnectorInterface)


async def test_the_default_connector_reaches_a_listener() -> None:
    server = await asyncio.start_server(lambda _reader, writer: writer.close(), "127.0.0.1", 0)
    async with server:
        port = server.sockets[0].getsockname()[1]

        _reader, writer = await AsyncioStreamConnector().open("127.0.0.1", port, timeout=2)

        assert writer.get_extra_info("peername") == ("127.0.0.1", port)
        writer.close()
        await writer.wait_closed()
