# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cache lane: pipelined reads and a memo that never outlives the server (ADR-0047 §10)."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import timedelta

import pytest

from tests.fakes.sockets import InMemoryRedis
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.dead_letter_reason import DeadLetterReason
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_cache_lane_config import SurfaceCacheLaneConfig
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.infrastructure.bootstrap.services.bounded_ttl_memo import BoundedTtlMemo
from vibey.infrastructure.engine.services.cache_lane_handler import CacheLaneHandler
from vibey.infrastructure.engine.services.interfaces.cache_lane_handler_interface import (
    CacheLaneHandlerInterface,
)
from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)

CALLER = SurfaceCaller(process="test")


class Ticks:
    """A monotonic clock for the server and the memo, moved by hand."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class HeldCache(PipelinedRedisCache):
    """The real client, whose pipelined read can be held after the server has answered."""

    def __init__(self, server: InMemoryRedis) -> None:
        super().__init__(url="redis://cache", connector=server.stream_connector())
        self.answered = asyncio.Event()
        self.release = asyncio.Event()
        self.release.set()
        self.failure: Exception | None = None

    async def get_many_with_ttl(self, keys: Sequence[str]) -> list[tuple[str | None, int]]:
        found = await super().get_many_with_ttl(keys)
        self.answered.set()
        await self.release.wait()
        if self.failure is not None:
            raise self.failure
        return found


class Lane:
    def __init__(self, **settings: object) -> None:
        self.ticks = Ticks()
        self.clock = FakeClock()
        self.server = InMemoryRedis(clock=self.ticks)
        self.cache = HeldCache(self.server)
        self.settings = SurfacesConfig(**settings)  # type: ignore[arg-type]
        lane = self.settings.cache
        self.memo: BoundedTtlMemo[str, str] = BoundedTtlMemo(
            lane.memo_max_entries, clock=self.ticks
        )
        self.handler = CacheLaneHandler(
            cache=self.cache, settings=self.settings, clock=self.clock, memo=self.memo
        )
        self._asked = 0

    def request(self, operation: str, **args: object) -> SurfaceRequest:
        self._asked += 1
        now = self.clock.now()
        return SurfaceRequest(
            request_id=f"r-{self._asked}",
            op_id=f"o-{self._asked}",
            surface=SurfaceName.CACHE,
            operation=operation,
            args=args,
            requested_at=now,
            start_by=now + timedelta(seconds=30),
            caller=CALLER,
        )

    async def get(self, key: str) -> object:
        outcome = await self.handler.execute(self.request("get", key=key))
        assert outcome.status is ReplyStatus.OK, outcome.detail
        return outcome.result

    async def set(self, key: str, value: str, ttl: int | None = None) -> None:
        outcome = await self.handler.execute(
            self.request("set", key=key, value=value, ttl_seconds=ttl)
        )
        assert outcome.status is ReplyStatus.OK, outcome.detail

    async def delete(self, key: str) -> None:
        outcome = await self.handler.execute(self.request("delete", key=key))
        assert outcome.status is ReplyStatus.OK, outcome.detail

    def reads(self) -> list[str]:
        return [command[1] for command in self.server.commands if command[0] == "GET"]


async def test_concurrent_reads_share_one_pipeline() -> None:
    lane = Lane()
    keys = [f"k{i}" for i in range(16)]
    lane.server.store.update({key: key.upper() for key in keys})

    values = await asyncio.gather(*(lane.get(key) for key in keys))

    assert values == [key.upper() for key in keys]
    assert len(lane.server.commands) == 32
    assert lane.handler.stats().batches == 1


async def test_reads_of_one_key_in_one_turn_ask_for_it_once() -> None:
    lane = Lane()
    lane.server.store["k"] = "v"

    assert await asyncio.gather(lane.get("k"), lane.get("k")) == ["v", "v"]

    assert lane.reads() == ["k"]


async def test_a_lone_read_flushes_without_a_timer() -> None:
    lane = Lane()

    outcome = await asyncio.wait_for(lane.handler.execute(lane.request("get", key="k")), 2)

    assert (outcome.status, outcome.result, outcome.attempts) == (ReplyStatus.OK, None, 1)
    assert outcome.started_at == outcome.finished_at == lane.clock.now()


async def test_a_hit_touches_no_valkey() -> None:
    lane = Lane()
    lane.server.store["k"] = "v"
    await lane.get("k")
    lane.server.commands.clear()

    outcome = await lane.handler.execute(lane.request("get", key="k"))

    assert (outcome.status, outcome.result, outcome.attempts) == (ReplyStatus.OK, "v", 0)
    assert lane.server.commands == []


async def test_the_memo_never_outlives_pttl() -> None:
    lane = Lane()
    await lane.cache.set("k", "v", ttl_seconds=1)
    await lane.get("k")

    lane.ticks.now += 0.5
    lane.server.commands.clear()
    assert await lane.get("k") == "v"
    assert lane.reads() == []

    lane.ticks.now += 0.5
    assert await lane.get("k") is None
    assert lane.reads() == ["k"]


async def test_the_time_a_read_took_comes_off_its_memo_ttl() -> None:
    lane = Lane()
    await lane.cache.set("k", "v", ttl_seconds=10)
    lane.cache.release.clear()
    reading = asyncio.create_task(lane.get("k"))
    await lane.cache.answered.wait()
    lane.clock.advance(timedelta(seconds=4))
    lane.ticks.now += 4
    lane.cache.release.set()
    await reading

    lane.ticks.now += 6

    assert lane.memo.get("k") is None


async def test_an_absent_key_and_an_oversized_value_are_not_memoized() -> None:
    lane = Lane(cache=SurfaceCacheLaneConfig(memo_max_value_bytes=3))
    lane.server.store["long"] = "abcd"

    await lane.get("long")
    await lane.get("missing")
    await lane.set("written", "abcd")

    assert len(lane.memo) == 0


async def test_a_read_racing_a_write_is_not_memoized() -> None:
    lane = Lane()
    lane.server.store["k"] = "old"
    lane.cache.release.clear()
    reading = asyncio.create_task(lane.get("k"))
    await lane.cache.answered.wait()

    await lane.delete("k")
    lane.cache.release.set()

    assert await reading == "old"
    assert lane.memo.get("k") is None
    assert await lane.get("k") is None


async def test_a_read_made_while_a_write_is_retrying_does_not_survive_it() -> None:
    lane = Lane()
    lane.server.store["k"] = "old"
    entered, release = asyncio.Event(), asyncio.Event()

    class SlowWrite(SurfaceOperationHandler):
        async def execute(self, request: SurfaceRequest):  # type: ignore[no-untyped-def]
            entered.set()
            await release.wait()
            return await super().execute(request)

    handler = CacheLaneHandler(
        cache=lane.cache,
        settings=lane.settings,
        clock=lane.clock,
        memo=lane.memo,
        writes=SlowWrite(adapter=lane.cache, settings=lane.settings, clock=lane.clock),
    )
    writing = asyncio.create_task(handler.execute(lane.request("delete", key="k")))
    await entered.wait()
    during = await handler.execute(lane.request("get", key="k"))
    release.set()
    await writing

    after = await handler.execute(lane.request("get", key="k"))

    assert (during.result, after.result) == ("old", None)


async def test_two_overlapping_writes_leave_nothing_in_the_memo() -> None:
    lane = Lane()

    await asyncio.gather(lane.set("k", "a"), lane.set("k", "b"))

    assert lane.memo.get("k") is None
    assert await lane.get("k") == lane.server.store["k"]


async def test_set_and_delete_keep_the_memo_coherent() -> None:
    lane = Lane()
    await lane.set("k", "one")
    await lane.set("k", "two", ttl=60)
    lane.server.commands.clear()

    assert await lane.get("k") == "two"
    assert lane.server.commands == []

    await lane.delete("k")
    assert await lane.get("k") is None
    assert lane.reads() == ["k"]


async def test_a_refused_write_is_returned_and_drops_the_old_value() -> None:
    lane = Lane()
    await lane.set("k", "v")
    lane.server.reply_next(b"-ERR no\r\n")

    outcome = await lane.handler.execute(lane.request("set", key="k", value="w", ttl_seconds=None))

    assert outcome.status is ReplyStatus.ERROR
    assert lane.memo.get("k") is None


async def test_a_failed_pipeline_fails_its_batch_only() -> None:
    lane = Lane()
    lane.server.store.update({"a": "1", "b": "2"})
    lane.server.hang_up_next()

    failed = await asyncio.gather(
        lane.handler.execute(lane.request("get", key="a")),
        lane.handler.execute(lane.request("get", key="b")),
    )

    assert [outcome.status for outcome in failed] == [ReplyStatus.ERROR] * 2
    assert all(outcome.dead_reason is DeadLetterReason.FAILED for outcome in failed)
    assert all("redis pipeline failed" in outcome.detail for outcome in failed)
    assert await lane.get("a") == "1"
    assert len(lane.server.opened) == 2


async def test_a_cancelled_read_leaves_the_rest_of_its_batch_answered() -> None:
    lane = Lane()
    lane.server.store.update({"a": "1", "b": "2"})
    lane.cache.release.clear()
    first = asyncio.create_task(lane.get("a"))
    second = asyncio.create_task(lane.get("b"))
    await lane.cache.answered.wait()

    first.cancel()
    lane.cache.release.set()

    assert await second == "2"
    with pytest.raises(asyncio.CancelledError):
        await first


@pytest.mark.parametrize(
    "cache", [SurfaceCacheLaneConfig(memo=False), SurfaceCacheLaneConfig(memo_max_entries=0)]
)
async def test_the_memo_can_be_disabled(cache: SurfaceCacheLaneConfig) -> None:
    server = InMemoryRedis()
    handler = CacheLaneHandler(
        cache=PipelinedRedisCache(url="redis://cache", connector=server.stream_connector()),
        settings=SurfacesConfig(cache=cache),
        clock=FakeClock(),
    )
    lane = Lane()

    for operation, args in (
        ("set", {"key": "k", "value": "v", "ttl_seconds": None}),
        ("get", {"key": "k"}),
        ("get", {"key": "k"}),
        ("delete", {"key": "k"}),
    ):
        await handler.execute(lane.request(operation, **args))

    assert [command[0] for command in server.commands].count("GET") == 2
    assert handler.stats().memo_hits == 0


async def test_the_default_memo_serves_a_second_read() -> None:
    server = InMemoryRedis()
    server.store["k"] = "v"
    handler = CacheLaneHandler(
        cache=PipelinedRedisCache(url="redis://cache", connector=server.stream_connector()),
        settings=SurfacesConfig(),
        clock=FakeClock(),
    )
    lane = Lane()

    await handler.execute(lane.request("get", key="k"))
    await handler.execute(lane.request("get", key="k"))

    assert handler.stats().memo_hits == 1


async def test_batches_are_capped_at_read_prefetch() -> None:
    lane = Lane(read_prefetch=3)

    await asyncio.gather(*(lane.get(f"k{i}") for i in range(7)))

    assert (lane.handler.stats().batches, lane.handler.stats().batched_reads) == (3, 7)


async def test_stats_count_hits_misses_and_batches() -> None:
    lane = Lane()
    await lane.set("k", "v")
    await lane.get("k")
    await lane.get("other")

    stats = lane.handler.stats()
    lane.handler.reset_stats()
    after = lane.handler.stats()

    assert (stats.memo_hits, stats.memo_misses, stats.batches, stats.batched_reads) == (1, 1, 1, 1)
    assert (after.memo_hits, after.memo_misses, after.batches, after.batched_reads) == (0, 0, 0, 0)
    assert after.generation == stats.generation > 0


async def test_an_expired_read_is_not_started() -> None:
    lane = Lane()
    request = lane.request("get", key="k")
    lane.clock.advance(timedelta(seconds=31))

    outcome = await lane.handler.execute(request)

    assert (outcome.status, outcome.dead_reason) == (ReplyStatus.EXPIRED, DeadLetterReason.EXPIRED)
    assert lane.server.commands == []


@pytest.mark.parametrize("operation", ["get", "set", "delete"])
async def test_a_malformed_request_is_rejected(operation: str) -> None:
    lane = Lane()

    outcome = await lane.handler.execute(lane.request(operation, wrong="k"))

    assert (outcome.status, outcome.dead_reason) == (
        ReplyStatus.REJECTED,
        DeadLetterReason.MALFORMED,
    )
    assert lane.server.commands == []


async def test_only_the_cache_surface_is_served() -> None:
    lane = Lane()
    request = lane.request("get", key="k")
    foreign = SurfaceRequest(
        request_id="r",
        op_id="o",
        surface=SurfaceName.SECRETS,
        operation="get_secret",
        args={"key": "k"},
        requested_at=request.requested_at,
        start_by=request.start_by,
        caller=CALLER,
    )

    with pytest.raises(ValueError, match="cache"):
        await lane.handler.execute(foreign)
    with pytest.raises(ValueError, match="_ping"):
        await lane.handler.execute(lane.request("_ping"))


def test_handler_satisfies_its_interface() -> None:
    assert isinstance(Lane().handler, CacheLaneHandlerInterface)


async def test_a_cancelled_flight_leaves_no_read_waiting() -> None:
    class Stopped(PipelinedRedisCache):
        async def get_many_with_ttl(self, keys: Sequence[str]) -> list[tuple[str | None, int]]:
            raise asyncio.CancelledError

    lane = Lane()
    handler = CacheLaneHandler(
        cache=Stopped(url="redis://cache"), settings=lane.settings, clock=lane.clock
    )

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(handler.execute(lane.request("get", key="k")), 2)


async def test_a_read_cancelled_before_its_batch_fails_is_skipped() -> None:
    lane = Lane()
    lane.cache.release.clear()
    first = asyncio.create_task(lane.get("a"))
    second = asyncio.create_task(lane.handler.execute(lane.request("get", key="b")))
    await lane.cache.answered.wait()

    first.cancel()
    lane.cache.failure = OSError("gone")
    lane.cache.release.set()

    assert (await second).status is ReplyStatus.ERROR
    with pytest.raises(asyncio.CancelledError):
        await first
