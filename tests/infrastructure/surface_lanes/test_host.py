# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The lane's lifecycle: lease or standby, consume, tick, exit on lease loss, drain on stop."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
from uuid import UUID, uuid4

import pytest

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import LogLine, RecordingLogger
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.surface_lanes import RecordingLatencyRecorder
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from tests.fakes.system import FakeClock
from vibey.domain.engine.contracts.surface_request import SurfaceRequest
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.reply_status import ReplyStatus
from vibey.domain.engine.models.surface_caller import SurfaceCaller
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.services.lane_capacity_tuning import LaneCapacityTuning
from vibey.domain.engine.services.surface_protocol_codec import SurfaceProtocolCodec
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.bootstrap.services.in_memory_amqp_leases import InMemoryAmqpLeases
from vibey.infrastructure.engine.models.operation_outcome import OperationOutcome
from vibey.infrastructure.engine.services.in_memory_tracker import InMemoryTracker
from vibey.infrastructure.engine.services.interfaces.surface_lane_host_interface import (
    SurfaceLaneHostInterface,
)
from vibey.infrastructure.engine.services.lane_capacity_recorder import LaneCapacityRecorder
from vibey.infrastructure.engine.services.surface_caller_scope import SurfaceCallerScope
from vibey.infrastructure.engine.services.surface_dead_letter_reconciler import (
    SurfaceDeadLetterReconciler,
)
from vibey.infrastructure.engine.services.surface_lane_client import SurfaceLaneClient
from vibey.infrastructure.engine.services.surface_lane_host import SurfaceLaneHost
from vibey.infrastructure.engine.services.surface_lane_meter import SurfaceLaneMeter
from vibey.infrastructure.engine.services.surface_lane_topology import SurfaceLaneTopology
from vibey.infrastructure.engine.services.surface_ledger_recorder import SurfaceLedgerRecorder
from vibey.infrastructure.engine.services.surface_operation_handler import (
    SurfaceOperationHandler,
)
from vibey.infrastructure.engine.services.surface_reply_router import SurfaceReplyRouter
from vibey.infrastructure.engine.services.surface_request_dispatcher import (
    SurfaceRequestDispatcher,
)

NAMES = SurfaceQueueNames()
CODEC = SurfaceProtocolCodec()


class Ticker:
    """A sleep that returns only when a test says time has passed."""

    def __init__(self) -> None:
        self.waiting: list[tuple[float, asyncio.Future[None]]] = []

    async def __call__(self, seconds: float) -> None:
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.waiting.append((seconds, future))
        await future

    async def tick(self, seconds: float) -> None:
        await until(lambda: any(s == seconds and not f.done() for s, f in self.waiting))
        for s, future in self.waiting:
            if s == seconds and not future.done():
                future.set_result(None)


class Blocking:
    """An executor that holds every operation until released, and counts them."""

    def __init__(self) -> None:
        self.running: list[str] = []
        self.most: dict[str, int] = {}
        self.done: list[str] = []
        self.release = asyncio.Semaphore(0)

    async def execute(self, request: SurfaceRequest) -> OperationOutcome:
        self.running.append(request.operation)
        now = self.running.count(request.operation)
        self.most[request.operation] = max(now, self.most.get(request.operation, 0))
        await self.release.acquire()
        self.running.remove(request.operation)
        self.done.append(request.request_id)
        return OperationOutcome(ReplyStatus.OK)


async def until(condition: Callable[[], object]) -> None:
    async with asyncio.timeout(5):
        while not condition():
            await asyncio.sleep(0)


class _Fleet:
    def __init__(self, project_id: UUID) -> None:
        self._project_id = project_id

    async def ensure(self) -> UUID:
        return self._project_id


class Prefetches(InMemoryAmqpClient):
    """The broker, noting the prefetch of each consumer it starts."""

    def __init__(self) -> None:
        super().__init__()
        self.asked: list[tuple[str, int]] = []

    async def consume(self, queue: str, *, prefetch: int, handler: object) -> str:
        self.asked.append((queue, prefetch))
        return await super().consume(queue, prefetch=prefetch, handler=handler)  # type: ignore[arg-type]


def measure_reads(lane: Lane, seconds: float, count: int = 50) -> None:
    for n in range(count):
        started = lane.clock.now()
        request = SurfaceRequest(
            request_id=f"r{n}",
            op_id=f"r{n}",
            surface=lane.surface,
            operation="get_ticket_status",
            args={},
            requested_at=started,
            start_by=started + timedelta(seconds=30),
            caller=SurfaceCaller(process="test"),
        )
        lane.meter.observe(
            request,
            OperationOutcome(
                ReplyStatus.OK,
                started_at=started,
                finished_at=started + timedelta(seconds=seconds),
            ),
        )


class Lane:
    def __init__(
        self,
        surface: SurfaceName = SurfaceName.TRACKER,
        *,
        client: InMemoryAmqpClient | None = None,
        leases: InMemoryAmqpLeases | None = None,
        logger: RecordingLogger | None = None,
        executor: Blocking | None = None,
        reconciler: object = None,
        instance: str = "one",
        tuned: bool = False,
        **settings: int,
    ) -> None:
        self.surface = surface
        self.clock = FakeClock()
        self.client = client or InMemoryAmqpClient()
        self.leases = leases or InMemoryAmqpLeases()
        self.logger = logger or RecordingLogger()
        self.ticker = Ticker()
        self.stop = asyncio.Event()
        self.settings = SurfacesConfig(**settings)  # type: ignore[arg-type]
        recorder = SurfaceLedgerRecorder(
            ledger=InMemoryLedgerRepository(None),
            projects=InMemoryProjectRepository(),
            clock=self.clock,
            logger=self.logger,
        )
        meter = SurfaceLaneMeter(
            reads=frozenset({"get_ticket_status"}),
            surface=surface,
            instance=instance,
            logger=self.logger,
            clock=self.clock,
            latency=RecordingLatencyRecorder(),
        )
        self.meter = meter
        self.fleet_ledger = InMemoryLedgerRepository(None)
        self.fleet = uuid4()
        dispatcher = SurfaceRequestDispatcher(
            surface=surface,
            client=self.client,
            names=NAMES,
            executor=executor
            or SurfaceOperationHandler(
                adapter=InMemoryTracker(), settings=self.settings, clock=self.clock
            ),
            guarded=None,
            recorder=recorder,
            meter=meter,
            clock=self.clock,
            logger=self.logger,
            instance=instance,
            backend="InMemoryTracker",
            started_at=self.clock.now(),
        )
        self.host = SurfaceLaneHost(
            surface=surface,
            client=self.client,
            leases=self.leases,
            topology=SurfaceLaneTopology(self.client, NAMES, self.settings),
            names=NAMES,
            dispatcher=dispatcher,
            reconciler=reconciler  # type: ignore[arg-type]
            or SurfaceDeadLetterReconciler(
                surface=surface,
                client=self.client,
                names=NAMES,
                dead_letters=InMemorySurfaceDeadLetterRepository(self.clock),
                operations=InMemorySurfaceOperationRepository(self.clock),
                recorder=recorder,
                settings=self.settings,
                clock=self.clock,
                logger=self.logger,
                instance=instance,
            ),
            meter=meter,
            settings=self.settings,
            logger=self.logger,
            backend="InMemoryTracker",
            instance=instance,
            sleep=self.ticker,
            capacity=LaneCapacityTuning() if tuned else None,
            capacity_recorder=(
                LaneCapacityRecorder(self.fleet_ledger, _Fleet(self.fleet), clock=self.clock)
                if tuned
                else None
            ),
        )

    async def start(self) -> asyncio.Task[int]:
        await self.client.connect()
        running = asyncio.create_task(self.host.run(self.stop))
        await until(lambda: self.lines("surface.lane.started"))
        await until(lambda: self.ticker.waiting)
        return running

    async def publish(self, n: int, operation: str, *, read: bool) -> None:
        now = self.clock.now()
        request = SurfaceRequest(
            request_id=f"{operation}-{n}",
            op_id=f"op-{n}",
            surface=self.surface,
            operation=operation,
            args={"key": "k"} if operation == "get" else {"key": "k", "value": "v"},
            requested_at=now,
            start_by=now + timedelta(seconds=30),
            caller=SurfaceCaller(process="test"),
        )
        key = NAMES.read_key if read else NAMES.write_key
        await self.client.publish(
            NAMES.request_exchange(),
            key(self.surface),
            CODEC.request_to_bytes(request),
            AmqpProperties(),
        )

    def lines(self, event: str) -> list[LogLine]:
        return [line for line in self.logger.lines if line.event == event]

    async def consumers(self) -> tuple[int | None, int | None]:
        return (
            await self.client.consumer_count(NAMES.write_queue(self.surface)),
            await self.client.consumer_count(NAMES.read_queue(self.surface)),
        )


async def test_the_second_host_is_a_standby_until_the_lease_frees() -> None:
    client, leases = InMemoryAmqpClient(), InMemoryAmqpLeases()
    first = Lane(client=client, leases=leases)
    second = Lane(client=client, leases=leases, instance="two")
    running = await first.start()
    waiting = asyncio.create_task(second.host.run(second.stop))
    poll = second.settings.standby_poll_seconds

    await second.ticker.tick(poll)
    await second.ticker.tick(poll)

    (standby,) = second.lines("surface.lane.standby")
    assert standby.fields == {"surface": "tracker", "instance": "two"}
    assert await first.consumers() == (1, 1)

    first.stop.set()
    assert await running == 0
    await second.ticker.tick(poll)
    await until(lambda: second.lines("surface.lane.started"))
    assert await second.consumers() == (1, 1)
    second.stop.set()
    assert await waiting == 0


async def test_a_standby_told_to_stop_consumes_nothing() -> None:
    leases = InMemoryAmqpLeases()
    await leases.acquire_exclusive(NAMES.lock_queue(SurfaceName.TRACKER))
    lane = Lane(leases=leases)
    await lane.client.connect()
    running = asyncio.create_task(lane.host.run(lane.stop))
    await until(lambda: lane.ticker.waiting)

    lane.stop.set()

    assert await running == SurfaceLaneHost.EXIT_OK
    assert not lane.lines("surface.lane.started")


async def test_a_request_is_answered_end_to_end() -> None:
    lane = Lane()
    running = await lane.start()
    router = SurfaceReplyRouter(lane.client, logger=RecordingLogger())
    client = SurfaceLaneClient(
        client=lane.client,
        topology=SurfaceLaneTopology(lane.client, NAMES, lane.settings),
        router=router,
        names=NAMES,
        settings=lane.settings,
        clock=lane.clock,
        caller=SurfaceCallerScope(process="test"),
    )

    ticket = await client.call(
        SurfaceName.TRACKER, "create_ticket", {"title": "t", "description": "d"}
    )

    assert ticket
    lane.stop.set()
    assert await running == 0


async def test_reads_are_concurrent_and_writes_are_fifo() -> None:
    executor = Blocking()
    lane = Lane(SurfaceName.CACHE, executor=executor, read_prefetch=32)
    running = await lane.start()

    for n in range(2):
        await lane.publish(n, "set", read=False)
    for n in range(32):
        await lane.publish(n, "get", read=True)

    await until(lambda: executor.running.count("get") == 32)
    assert executor.running.count("set") == 1
    for _ in range(34):
        executor.release.release()
    await until(lambda: len(executor.done) == 34)
    assert executor.most == {"get": 32, "set": 1}
    assert [d for d in executor.done if d.startswith("set")] == ["set-0", "set-1"]
    lane.stop.set()
    assert await running == 0


async def test_losing_the_lease_exits_three() -> None:
    executor = Blocking()
    lane = Lane(SurfaceName.CACHE, executor=executor)
    running = await lane.start()
    await lane.publish(0, "set", read=False)
    await until(lambda: executor.running)
    holder = lane.leases.holder(NAMES.lock_queue(SurfaceName.CACHE))
    assert holder is not None

    holder.simulate_loss()

    assert await running == SurfaceLaneHost.EXIT_LEASE_LOST == 3
    assert await lane.consumers() == (0, 0)
    assert lane.lines("surface.lane.lease_lost")[0].level == "error"
    assert not lane.lines("surface.lane.stopped")


async def test_stop_drains_in_flight_work_and_releases() -> None:
    executor = Blocking()
    lane = Lane(SurfaceName.CACHE, executor=executor)
    running = await lane.start()
    await lane.publish(0, "set", read=False)
    await until(lambda: executor.running)

    lane.stop.set()
    executor.release.release()

    assert await running == 0
    assert executor.done == ["set-0"]
    assert lane.leases.holder(NAMES.lock_queue(SurfaceName.CACHE)) is None
    assert await lane.consumers() == (0, 0)
    (stopped,) = lane.lines("surface.lane.stopped")
    assert (stopped.fields["in_flight_left"], stopped.fields["lease_released"]) == (0, True)
    assert lane.lines("surface.lane.measured")  # the last tick


async def test_the_drain_is_bounded_by_the_grace() -> None:
    executor = Blocking()
    lane = Lane(SurfaceName.CACHE, executor=executor, drain_grace_seconds=1)
    running = await lane.start()
    await lane.publish(0, "set", read=False)
    await until(lambda: executor.running)

    lane.stop.set()

    assert await running == 0
    (stopped,) = lane.lines("surface.lane.stopped")
    assert (stopped.fields["in_flight_left"], stopped.fields["lease_released"]) == (1, False)
    assert not executor.done
    # Still held: a successor must not write beside the write that is still running. The
    # broker frees it, and redelivers the message, when this process's connection closes.
    assert lane.leases.holder(NAMES.lock_queue(lane.surface)) is not None


async def test_each_tick_reconciles_and_measures() -> None:
    lane = Lane()
    running = await lane.start()
    await lane.client.publish(
        NAMES.dead_exchange(), NAMES.write_key(lane.surface), b"junk", AmqpProperties()
    )

    await lane.ticker.tick(lane.settings.reconcile_interval_seconds)
    await until(lambda: lane.lines("surface.lane.measured"))

    assert lane.lines("surface.dead_letters_drained")
    (measured,) = lane.lines("surface.lane.measured")
    assert {"write_depth", "read_depth", "dead_depth"} <= set(measured.fields)
    lane.stop.set()
    assert await running == 0


async def test_a_failing_tick_does_not_stop_the_lane() -> None:
    class Failing:
        async def drain(self) -> int:
            raise ConnectionError("password=secret")

    lane = Lane(reconciler=Failing())
    running = await lane.start()
    interval = lane.settings.reconcile_interval_seconds

    await lane.ticker.tick(interval)
    await lane.ticker.tick(interval)
    await until(lambda: len(lane.lines("surface.lane.measured")) == 2)

    failed = lane.lines("surface.lane.tick_failed")[0]
    assert (failed.level, failed.fields["error"]) == ("error", "ConnectionError")
    assert "secret" not in repr(failed)
    assert not running.done()
    lane.stop.set()
    assert await running == 0


async def test_a_delivery_that_raises_is_abandoned() -> None:
    class Raising(InMemoryAmqpClient):
        """An acknowledgement that fails, as on a channel that has just closed."""

        async def _settle(self, delivery, outcome):  # type: ignore[no-untyped-def,override]
            if outcome == "complete" or self.abandon_fails:
                raise ConnectionError("closed")
            return await super()._settle(delivery, outcome)

        abandon_fails = False

    client = Raising()
    lane = Lane(SurfaceName.CACHE, client=client, delivery_limit=1)
    running = await lane.start()
    await lane.publish(0, "get", read=True)
    await until(lambda: len(lane.lines("surface.lane.delivery_failed")) >= 2)

    read = NAMES.read_queue(lane.surface)
    assert await client.queue_depth(read) == 0  # abandoned to its limit, never stuck
    client.abandon_fails = True
    await lane.publish(1, "get", read=True)
    await until(lambda: lane.lines("surface.lane.abandon_failed"))
    lane.stop.set()
    assert await running == 0


async def test_a_failing_cancel_or_release_is_logged_not_raised() -> None:
    class Broken(InMemoryAmqpClient):
        async def cancel(self, tag: str) -> None:
            raise ConnectionError("gone")

    lane = Lane(client=Broken())
    running = await lane.start()
    lease = lane.leases.holder(NAMES.lock_queue(lane.surface))
    assert lease is not None

    async def refuse() -> None:
        raise ConnectionError("gone")

    lease.release = refuse  # type: ignore[method-assign]
    lane.stop.set()

    assert await running == 0
    assert lane.lines("surface.lane.cancel_failed")
    assert lane.lines("surface.lane.release_failed")


async def test_the_start_line_names_the_backend() -> None:
    lane = Lane()
    running = await lane.start()

    (line,) = lane.lines("surface.lane.started")
    assert line.fields == {
        "surface": "tracker",
        "instance": "one",
        "backend": "InMemoryTracker",
        "read_prefetch": 64,
    }
    lane.stop.set()
    assert await running == 0


async def test_a_failing_measurement_does_not_stop_the_lane() -> None:
    class Unmeasurable(RecordingLogger):
        def info(self, event: str, **kwargs: object) -> None:
            if event == "surface.lane.measured":
                raise OSError("the log is full")
            super().info(event, **kwargs)

    lane = Lane(logger=Unmeasurable())
    running = await lane.start()

    await lane.ticker.tick(lane.settings.reconcile_interval_seconds)
    await until(lambda: lane.lines("surface.lane.tick_failed"))

    assert not running.done()
    lane.stop.set()
    assert await running == 0


def test_host_satisfies_its_interface() -> None:
    assert isinstance(Lane().host, SurfaceLaneHostInterface)


async def _changes(lane: Lane) -> list[dict[str, object]]:
    events = await lane.fleet_ledger.all_for_project(lane.fleet)
    return [dict(e.payload) for e in events if e.kind is EventKind.LANE_CAPACITY_CHANGED]


async def _retuned(lane: Lane, count: int) -> None:
    """Let one retune period pass and wait until the lane is waiting on the next."""
    period = lane.settings.lane_retune_seconds
    await lane.ticker.tick(period)
    await until(lambda: sum(s == period for s, _ in lane.ticker.waiting) > count)


async def test_read_capacity_rises_under_target_and_halves_over_it() -> None:
    client = Prefetches()
    lane = Lane(client=client, tuned=True)
    running = await lane.start()
    read, write = NAMES.read_queue(lane.surface), NAMES.write_queue(lane.surface)

    measure_reads(lane, 0.010)
    await _retuned(lane, 1)
    measure_reads(lane, 0.010)
    await _retuned(lane, 2)
    measure_reads(lane, 0.200)
    await _retuned(lane, 3)

    assert [p for q, p in client.asked if q == read] == [64, 72, 80, 40]
    assert [p for q, p in client.asked if q == write] == [1]
    assert await lane.consumers() == (1, 1)
    assert await _changes(lane) == [
        {"surface": "tracker", "from": 64, "to": 72, "p95_seconds": 0.01, "samples": 50},
        {"surface": "tracker", "from": 72, "to": 80, "p95_seconds": 0.01, "samples": 50},
        {"surface": "tracker", "from": 80, "to": 40, "p95_seconds": 0.2, "samples": 50},
    ]
    lane.stop.set()
    assert await running == 0
    assert await lane.consumers() == (0, 0)


async def test_too_few_reads_change_nothing() -> None:
    client = Prefetches()
    lane = Lane(client=client, tuned=True)
    running = await lane.start()

    measure_reads(lane, 0.010, count=49)
    await _retuned(lane, 1)

    assert len(client.asked) == 2 and await _changes(lane) == []
    lane.stop.set()
    assert await running == 0


async def test_a_retune_that_cannot_be_ledgered_is_logged_and_the_lane_serves_on() -> None:
    lane = Lane(tuned=True)
    running = await lane.start()
    lane.fleet_ledger.fail_next_append(RuntimeError("down"))

    measure_reads(lane, 0.010)
    await _retuned(lane, 1)

    (failed,) = lane.lines("surface.lane.retune_failed")
    assert failed.fields["error"] == "RuntimeError"
    assert await lane.consumers() == (1, 1)
    lane.stop.set()
    assert await running == 0


async def test_no_tuner_keeps_the_fixed_prefetch() -> None:
    client = Prefetches()
    lane = Lane(client=client)
    running = await lane.start()
    measure_reads(lane, 0.010)

    assert not any(s == lane.settings.lane_retune_seconds for s, _ in lane.ticker.waiting)
    assert [p for _, p in client.asked] == [1, 64]
    lane.stop.set()
    assert await running == 0


async def test_a_tuner_without_a_ledger_is_refused() -> None:
    lane = Lane()

    with pytest.raises(ValueError, match="pass both or neither"):
        SurfaceLaneHost(
            surface=lane.surface,
            client=lane.client,
            leases=lane.leases,
            topology=SurfaceLaneTopology(lane.client, NAMES, lane.settings),
            names=NAMES,
            dispatcher=None,  # type: ignore[arg-type]
            reconciler=None,  # type: ignore[arg-type]
            meter=lane.meter,
            settings=lane.settings,
            logger=lane.logger,
            backend="InMemoryTracker",
            instance="one",
            capacity=LaneCapacityTuning(),
        )
