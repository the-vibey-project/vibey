# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a surface lane measures, per operation and per interval (sub-doctrine 8.g)."""

from __future__ import annotations

import asyncio
from datetime import timedelta

from tests.fakes.observability import LogLine, RecordingLogger
from tests.fakes.sockets import InMemoryRedis
from tests.fakes.surface_lanes import RecordingLatencyRecorder
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services._latency_samples import _LatencySamples
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.cache_lane_handler import CacheLaneHandler
from vibey.infrastructure.engine.services.interfaces.latency_recorder_interface import (
    LatencyRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_lane_meter_interface import (
    SurfaceLaneMeterInterface,
)
from vibey.infrastructure.engine.services.latency_recorder import LatencyRecorder
from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache
from vibey.infrastructure.engine.services.surface_lane_meter import SurfaceLaneMeter

QUEUES = {"write": "q.write", "read": "q.read"}


class Lane:
    def __init__(self) -> None:
        self.clock = FakeClock()
        self.logger = RecordingLogger()
        self.latency = RecordingLatencyRecorder()
        self.meter = SurfaceLaneMeter(
            surface=SurfaceName.CACHE,
            instance="one",
            logger=self.logger,
            clock=self.clock,
            latency=self.latency,
        )

    def request(self, operation: str = "get", **args: object) -> SurfaceRequest:
        now = self.clock.now()
        return SurfaceRequest(
            request_id="r",
            op_id="o",
            surface=SurfaceName.CACHE,
            operation=operation,
            args=args,
            requested_at=now,
            start_by=now + timedelta(seconds=30),
            caller=SurfaceCaller(process="test"),
        )

    def observe(
        self,
        wait_ms: int = 0,
        service_ms: int = 0,
        status: ReplyStatus = ReplyStatus.OK,
        operation: str = "get",
    ) -> None:
        request = self.request(operation, key="secret-key")
        started = request.requested_at + timedelta(milliseconds=wait_ms)
        self.meter.observe(
            request,
            OperationOutcome(
                status,
                result="secret-value",
                detail="secret-detail",
                attempts=1,
                started_at=started,
                finished_at=started + timedelta(milliseconds=service_ms),
            ),
        )

    def lines(self, event: str) -> list[LogLine]:
        return [line for line in self.logger.lines if line.event == event]


async def _broker() -> InMemoryAmqpClient:
    client = InMemoryAmqpClient()
    await client.connect()
    for name in QUEUES.values():
        await client.declare_queue(name)
    return client


def test_an_operation_is_logged_without_its_values() -> None:
    lane = Lane()

    lane.observe(wait_ms=3, service_ms=7)

    (line,) = lane.lines("surface.operation")
    assert line.level == "info"
    assert line.fields == {
        "surface": "cache",
        "operation": "get",
        "status": "ok",
        "attempts": 1,
        "replayed": False,
        "instance": "one",
        "wait_ms": 3,
        "service_ms": 7,
    }
    assert "secret" not in repr(line)
    assert lane.latency.recorded == [("surface.cache.get", 0.007, False)]


def test_only_ok_and_not_found_are_not_errors() -> None:
    lane = Lane()

    for status in (ReplyStatus.NOT_FOUND, ReplyStatus.ERROR, ReplyStatus.PARKED):
        lane.observe(status=status)

    assert [error for _, _, error in lane.latency.recorded] == [False, True, True]


async def test_an_operation_that_never_started_has_no_times() -> None:
    lane = Lane()

    lane.meter.observe(lane.request(), OperationOutcome(ReplyStatus.EXPIRED))
    measured = await lane.meter.flush(await _broker(), {})

    (line,) = lane.lines("surface.operation")
    assert (line.fields["wait_ms"], line.fields["service_ms"]) == (None, None)
    assert lane.latency.recorded == []
    assert (measured["operations"], measured["service_ms_p50"]) == (1, None)


async def test_flush_reports_throughput_latency_depth_and_consumers() -> None:
    lane = Lane()
    client = await _broker()
    await client.publish("", "q.write", b"one", AmqpProperties())

    async def ignore(_: object) -> None:
        return None

    await client.consume("q.read", prefetch=1, handler=ignore)
    for n in range(1, 11):
        status = ReplyStatus.ERROR if n == 10 else ReplyStatus.OK
        lane.observe(wait_ms=n, service_ms=n * 10, status=status)
    lane.meter.observe_malformed()
    lane.clock.advance(timedelta(seconds=10))

    measured = await lane.meter.flush(client, QUEUES)

    assert measured == {
        "surface": "cache",
        "instance": "one",
        "interval_seconds": 10.0,
        "operations": 10,
        "by_status": {"ok": 9, "error": 1},
        "malformed": 1,
        "throughput_per_second": 1.0,
        "wait_ms_p50": 5,
        "wait_ms_p95": 10,
        "wait_ms_p99": 10,
        "service_ms_p50": 50,
        "service_ms_p95": 100,
        "service_ms_p99": 100,
        "write_depth": 1,
        "write_consumers": 0,
        "read_depth": 0,
        "read_consumers": 1,
    }
    (line,) = lane.lines("surface.lane.measured")
    assert line.fields == measured


async def test_flush_resets_the_interval() -> None:
    lane = Lane()
    client = await _broker()
    lane.observe(wait_ms=1, service_ms=1)
    lane.meter.observe_malformed()
    lane.clock.advance(timedelta(seconds=5))
    await lane.meter.flush(client, {})
    lane.clock.advance(timedelta(seconds=2))

    second = await lane.meter.flush(client, {})

    assert (second["interval_seconds"], second["operations"], second["malformed"]) == (2.0, 0, 0)
    assert (second["by_status"], second["throughput_per_second"]) == ({}, 0.0)
    assert second["wait_ms_p99"] is None


async def test_an_interval_of_no_time_has_no_throughput() -> None:
    lane = Lane()

    measured = await lane.meter.flush(await _broker(), {})

    assert measured["throughput_per_second"] is None


async def test_an_operation_observed_during_a_flush_is_counted_once() -> None:
    lane = Lane()
    asked, release = asyncio.Event(), asyncio.Event()

    class Slow(InMemoryAmqpClient):
        async def queue_depth(self, queue: str) -> int | None:
            asked.set()
            await release.wait()
            return 0

    flushing = asyncio.create_task(lane.meter.flush(Slow(), {"write": "q.write"}))
    await asked.wait()
    lane.observe()
    release.set()
    first = await flushing

    second = await lane.meter.flush(await _broker(), {})

    assert (first["operations"], second["operations"]) == (1, 0)


async def test_an_uninspectable_queue_reports_none() -> None:
    lane = Lane()

    class Broken(InMemoryAmqpClient):
        async def queue_depth(self, queue: str) -> int | None:
            if queue == "q.write":
                raise ConnectionError("broker gone, password=secret")
            return await super().queue_depth(queue)

    client = Broken()
    await client.connect()

    measured = await lane.meter.flush(client, {"write": "q.write", "dead": "q.never"})

    assert (measured["write_depth"], measured["write_consumers"]) == (None, None)
    assert (measured["dead_depth"], measured["dead_consumers"]) == (None, None)
    (warning,) = lane.lines("surface.lane.queue_uninspectable")
    assert warning.fields == {"surface": "cache", "queue": "q.write", "error": "ConnectionError"}
    assert len(lane.lines("surface.lane.measured")) == 1


async def test_cache_memo_counters_are_reported_and_reset() -> None:
    lane = Lane()
    server = InMemoryRedis()
    handler = CacheLaneHandler(
        cache=PipelinedRedisCache(url="redis://cache", connector=server.stream_connector()),
        settings=SurfacesConfig(),
        clock=lane.clock,
    )
    server.store["k"] = "v"
    await handler.execute(lane.request("get", key="k"))
    await handler.execute(lane.request("get", key="k"))
    client = await _broker()

    measured = await lane.meter.flush(client, {}, cache=handler)
    again = await lane.meter.flush(client, {}, cache=handler)

    names = ("memo_hits", "memo_misses", "batches", "batched_reads")
    assert [measured[name] for name in names] == [1, 1, 1, 1]
    assert [again[name] for name in names] == [0, 0, 0, 0]


def test_family_latency_recorder_feeds_the_family_histogram() -> None:
    operation = "surface.test.meter_feeds_family"

    LatencyRecorder().record(operation, 0.25, error=True)

    entry = _LatencySamples.latency_snapshot()[operation]
    assert (entry["count"], entry["errors"], entry["slow"], entry["max"]) == (1, 1, 0, 0.25)


def test_meter_satisfies_its_interfaces() -> None:
    assert isinstance(Lane().meter, SurfaceLaneMeterInterface)
    assert isinstance(LatencyRecorder(), LatencyRecorderInterface)
    assert isinstance(RecordingLatencyRecorder(), LatencyRecorderInterface)
    meter = SurfaceLaneMeter(
        surface=SurfaceName.BLOB, instance="one", logger=RecordingLogger(), clock=FakeClock()
    )
    assert isinstance(meter, SurfaceLaneMeterInterface)
