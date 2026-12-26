# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The cache-lane benchmark (#1020), with no service: an in-memory broker and Valkey."""

from __future__ import annotations

import pytest

from tests.fakes.sockets import InMemoryRedis
from tests.fakes.system import FakeClock
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.surface_benchmark_logger_interface import (
    SurfaceBenchmarkLoggerInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_benchmark_recorder_interface import (
    SurfaceBenchmarkRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_benchmark_interface import (
    SurfaceLaneBenchmarkInterface,
)
from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache
from vibey.infrastructure.engine.services.redis_cache_adapter import RedisCacheAdapter
from vibey.infrastructure.engine.services.surface_benchmark_logger import SurfaceBenchmarkLogger
from vibey.infrastructure.engine.services.surface_benchmark_recorder import (
    SurfaceBenchmarkRecorder,
)
from vibey.infrastructure.engine.services.surface_lane_benchmark import SurfaceLaneBenchmark

URL = "redis://cache:6379/0"
MODES = ("direct", "pipelined", "queue-hit", "queue-miss")
CELL = {"p50_ms", "p95_ms", "p99_ms", "ops_per_second"}


class Ticks:
    """A monotonic clock that moves only when something moves it."""

    def __init__(self) -> None:
        self.seconds = 0.0

    def __call__(self) -> float:
        return self.seconds


class SlowingCache(RedisCacheAdapter):
    """Its n-th get takes n milliseconds on `ticks`."""

    def __init__(self, server: InMemoryRedis, ticks: Ticks) -> None:
        super().__init__(url=URL, connector=server.connector())
        self._ticks = ticks
        self._gets = 0

    async def get(self, key: str) -> str | None:
        self._gets += 1
        self._ticks.seconds += self._gets / 1000
        return await super().get(key)


class Bench:
    def __init__(self, *, ticks: Ticks | None = None, direct: str = "plain") -> None:
        self.server = InMemoryRedis()
        self.amqp = InMemoryAmqpClient()
        self.ticks = ticks or Ticks()
        adapter = (
            SlowingCache(self.server, self.ticks)
            if direct == "slowing"
            else RedisCacheAdapter(url=URL, connector=self.server.connector())
        )
        self.pipelined = PipelinedRedisCache(url=URL, connector=self.server.stream_connector())
        self.benchmark = SurfaceLaneBenchmark(
            amqp=self.amqp,
            direct_cache=adapter,
            pipelined=self.pipelined,
            wall_clock=FakeClock(),
            clock=self.ticks,
            names=SurfaceQueueNames("bench-test"),
        )

    def gets(self) -> int:
        return sum(command[0] == "GET" for command in self.server.commands)


async def test_every_mode_and_concurrency_is_reported() -> None:
    bench = Bench()
    await bench.amqp.connect()

    report = await bench.benchmark.run(operations=20, warmup=2, concurrency=[1, 4])
    await bench.pipelined.close()

    modes = report["modes"]
    assert isinstance(modes, dict)
    assert set(modes) == set(MODES)
    for cells in modes.values():
        assert set(cells) == {"1", "4"}
        for cell in cells.values():
            assert set(cell) == CELL
    assert report["cache_server"] == "7.2.4"
    assert (report["operations"], report["warmup"]) == (20, 2)
    assert report["measured_at"] == "2026-01-01T00:00:00+00:00"
    for key in ("platform", "machine", "python"):
        assert report[key]
    # Nothing is left behind: not the seeded key, not one queue of its own.
    assert bench.server.store == {}
    for queue in ("bench-test.surface.cache", "bench-test.surface.cache.read"):
        assert await bench.amqp.queue_depth(queue) is None


async def test_percentiles_follow_the_clock() -> None:
    bench = Bench(direct="slowing")

    report = await bench.benchmark.run(operations=20, warmup=2, concurrency=[1], modes=["direct"])

    # The timed gets take 3..22 ms: nearest rank, over 250 ms in all.
    assert report["modes"] == {
        "direct": {"1": {"p50_ms": 12.0, "p95_ms": 21.0, "p99_ms": 22.0, "ops_per_second": 80.0}}
    }


@pytest.mark.parametrize(("mode", "gets"), [("queue-hit", 1), ("queue-miss", 22)])
async def test_the_memo_decides_whether_a_queued_read_reaches_valkey(mode: str, gets: int) -> None:
    bench = Bench()
    await bench.amqp.connect()

    await bench.benchmark.run(operations=20, warmup=2, concurrency=[1], modes=[mode])
    await bench.pipelined.close()

    assert bench.gets() == gets


@pytest.mark.parametrize(
    ("operations", "warmup", "concurrency", "modes"),
    [
        (0, 1, [1], MODES),
        (1, -1, [1], MODES),
        (1, 0, [], MODES),
        (1, 0, [0], MODES),
        (1, 0, [1], ["carrier-pigeon"]),
    ],
)
async def test_a_run_that_cannot_measure_is_refused(
    operations: int, warmup: int, concurrency: list[int], modes: list[str]
) -> None:
    bench = Bench()

    with pytest.raises(ValueError):
        await bench.benchmark.run(
            operations=operations, warmup=warmup, concurrency=concurrency, modes=modes
        )

    assert bench.server.commands == []


async def test_the_parts_satisfy_their_interfaces() -> None:
    assert isinstance(Bench().benchmark, SurfaceLaneBenchmarkInterface)
    recorder = SurfaceBenchmarkRecorder()
    assert isinstance(recorder, SurfaceBenchmarkRecorderInterface)
    assert await recorder.record_outcome(None, None, instance="i") is False  # type: ignore[arg-type]
    assert await recorder.record_parked(None, None) is False  # type: ignore[arg-type]
    assert (
        await recorder.record_requeued(
            surface="cache",
            operation="get",
            op_id="o",
            dead_letter_id=None,  # type: ignore[arg-type]
            new_request_id="n",
            answered_by="a",
            caller=None,  # type: ignore[arg-type]
        )
        is False
    )
    logger = SurfaceBenchmarkLogger()
    assert isinstance(logger, SurfaceBenchmarkLoggerInterface)
    assert logger.bind(a=1) is logger
    for write in (logger.debug, logger.info, logger.warning, logger.error):
        write("event", a=1)
