# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One model stays resident; the loop switches only between runs (#579)."""

import asyncio
import dataclasses
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from tests.fakes.loops import (
    FakeMeasuredResidencyBounds,
    FakeModelRuntime,
    FakeResidentScheduler,
    FakeSeatHost,
    InMemoryLoopMeasurementLog,
)
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.residency_bounds import ResidencyBounds
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.residency_schedule import ResidencySchedule
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.resident_seat_scheduler_interface import (
    ResidentSeatSchedulerInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_backlog_interface import (
    SeatBacklogInterface,
)
from vibey.infrastructure.engine.services.resident_seat_scheduler import ResidentSeatScheduler
from vibey.infrastructure.engine.services.seat_backlog import SeatBacklog

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
A, B = "gpt-oss-20b", "qwen3-coder-30b"
MODELS = {A: "gpt-oss:20b", B: "qwen3-coder:30b"}
LOOP = Loop.SOVEREIGNLOOP


class _Clock:
    def now(self) -> datetime:
        return NOW


class _SlipIn(FakeSeatHost):
    """A run slips in just before the cancel lands."""

    async def cancel(self) -> None:
        await super().cancel()
        self.busy = True
        asyncio.get_running_loop().call_later(0.1, setattr, self, "busy", False)


class _Rig:
    def __init__(
        self,
        *,
        runtime: FakeModelRuntime | None = None,
        config: LoopConfig | None = None,
        first: FakeSeatHost | None = None,
        tuner: FakeMeasuredResidencyBounds | None = None,
    ) -> None:
        self.hosts = {
            A: first or FakeSeatHost(seat=A, model=MODELS[A]),
            B: FakeSeatHost(seat=B, model=MODELS[B]),
        }
        self.amqp = InMemoryAmqpClient()
        self.names = RunQueueNames()
        self.runtime = runtime or FakeModelRuntime(())
        self.backlog = SeatBacklog()
        self.measurements = InMemoryLoopMeasurementLog()
        self.scheduler = ResidentSeatScheduler(
            loop_id=LOOP,
            hosts=self.hosts,
            models=MODELS,
            default_seat=A,
            amqp=self.amqp,
            names=self.names,
            runtime=self.runtime,
            schedule=ResidencySchedule(),
            backlog=self.backlog,
            config=config or LoopConfig(),
            clock=_Clock(),
            measurements=self.measurements,
            tuner=tuner,
        )

    async def start(self) -> "_Rig":
        await self.amqp.connect()
        await self.amqp.declare_exchange("seats", "direct")
        for seat in self.hosts:
            queue = self.names.seat_queue(LOOP, seat)
            await self.amqp.declare_queue(queue)
            await self.amqp.bind(queue, "seats", seat)
        await self.scheduler.start()
        return self

    async def work(self, seat: str) -> None:
        await self.amqp.publish("seats", seat, b"x", AmqpProperties(message_id=str(uuid4())))


async def test_start_declares_every_seat_and_consumes_only_the_resident() -> None:
    rig = await _Rig().start()

    assert rig.hosts[A].calls == ["declare", "consume"]
    assert rig.hosts[B].calls == ["declare"]
    assert (rig.scheduler.resident_seat, rig.scheduler.resident_model) == (A, MODELS[A])


@pytest.mark.parametrize(
    ("loaded", "resident"),
    [((MODELS[B],), B), ((MODELS[B], MODELS[A]), A), (None, A), (("other",), A)],
)
async def test_start_prefers_the_loaded_default_then_any_loaded_model(
    loaded: tuple[str, ...] | None, resident: str
) -> None:
    rig = await _Rig(runtime=FakeModelRuntime(loaded)).start()

    assert rig.scheduler.resident_seat == resident
    assert rig.hosts[resident].consuming is True


async def test_an_empty_resident_seat_switches_to_a_seat_with_work() -> None:
    rig = await _Rig().start()
    assert await rig.scheduler.tick() is None
    await rig.work(B)

    assert await rig.scheduler.tick() == B

    assert rig.hosts[A].calls[-1] == "cancel"
    assert rig.hosts[B].consuming is True
    assert rig.runtime.unloads == [MODELS[A]]
    [switch] = rig.measurements.records
    assert (switch.subject, switch.seat, switch.model, switch.outcome) == (
        MeasurementSubject.SWITCH,
        B,
        MODELS[B],
        f"{A}->{B}",
    )
    assert switch.latency_ms is not None and switch.latency_ms >= 0


async def test_no_switch_while_the_resident_is_busy() -> None:
    rig = await _Rig().start()
    rig.hosts[A].busy = True
    await rig.work(B)

    assert await rig.scheduler.tick() is None
    assert rig.runtime.unloads == []


async def test_the_starvation_bound_switches_after_max_wait_and_min_hold() -> None:
    rig = await _Rig().start()
    await rig.work(A)
    await rig.work(B)
    rig.backlog.forwarded(B, uuid4(), NOW - timedelta(seconds=901))

    assert await rig.scheduler.tick() is None
    await rig.scheduler.on_run_finished(B)
    assert rig.scheduler.resident_seat == A
    await rig.scheduler.on_run_finished(A)

    assert rig.scheduler.resident_seat == B


async def test_a_wait_inside_the_bound_never_switches() -> None:
    rig = await _Rig().start()
    await rig.work(A)
    await rig.work(B)
    rig.backlog.forwarded(B, uuid4(), NOW - timedelta(seconds=899))

    await rig.scheduler.on_run_finished(A)

    assert rig.scheduler.resident_seat == A


async def test_unload_on_switch_can_be_turned_off() -> None:
    config = dataclasses.replace(LoopConfig(), unload_on_switch=False)
    rig = await _Rig(config=config).start()
    await rig.work(B)

    assert await rig.scheduler.tick() == B

    assert rig.runtime.unloads == []
    assert rig.measurements.records[-1].latency_ms is None


async def test_a_switch_waits_for_a_run_that_slipped_in() -> None:
    rig = await _Rig(first=_SlipIn(seat=A, model=MODELS[A])).start()
    await rig.work(B)
    began = asyncio.get_running_loop().time()

    assert await rig.scheduler.tick() == B

    assert asyncio.get_running_loop().time() - began >= 0.09
    assert rig.hosts[A].busy is False
    assert rig.runtime.unloads == [MODELS[A]]


async def test_run_forever_ticks_until_stopped() -> None:
    config = dataclasses.replace(LoopConfig(), schedule_interval_seconds=0.01)
    rig = await _Rig(config=config).start()
    await rig.work(B)
    task = asyncio.create_task(rig.scheduler.run_forever())
    for _ in range(200):
        if rig.scheduler.resident_seat == B:
            break
        await asyncio.sleep(0.01)

    await rig.scheduler.stop()
    await asyncio.wait_for(task, 2)

    assert rig.scheduler.resident_seat == B


def test_backlog_ages_from_the_first_forward_and_trims_to_depth() -> None:
    backlog, first, second, third = SeatBacklog(), uuid4(), uuid4(), uuid4()
    for run_id, age in ((first, 30), (first, 5), (second, 20), (third, 10)):
        backlog.forwarded(B, run_id, NOW - timedelta(seconds=age))
    assert (backlog.pending(B), backlog.oldest_wait_seconds(B, NOW)) == (3, 30.0)

    backlog.trim(B, 1)
    assert backlog.oldest_wait_seconds(B, NOW) == 10.0
    assert backlog.oldest_wait_seconds(B, NOW - timedelta(seconds=60)) == 0.0
    backlog.started(B, third)

    assert (backlog.pending(B), backlog.oldest_wait_seconds(B, NOW)) == (0, None)
    assert (backlog.pending("nope"), backlog.oldest_wait_seconds("nope", NOW)) == (0, None)


def test_the_scheduler_refuses_a_default_without_a_host_or_mismatched_models() -> None:
    rig = _Rig()
    for default_seat, models in (("nope", MODELS), (A, {A: MODELS[A]})):
        with pytest.raises(ValueError):
            ResidentSeatScheduler(
                loop_id=LOOP,
                hosts=rig.hosts,
                models=models,
                default_seat=default_seat,
                amqp=rig.amqp,
                names=rig.names,
                runtime=rig.runtime,
                schedule=ResidencySchedule(),
                backlog=rig.backlog,
                config=LoopConfig(),
                clock=_Clock(),
                measurements=rig.measurements,
            )


async def test_classes_and_fakes_satisfy_their_interfaces() -> None:
    assert isinstance(_Rig().scheduler, ResidentSeatSchedulerInterface)
    assert isinstance(SeatBacklog(), SeatBacklogInterface)
    fake = FakeResidentScheduler(next_seat=B)
    assert isinstance(fake, ResidentSeatSchedulerInterface)
    await fake.start()
    assert await fake.tick() == B
    assert await fake.tick() is None
    await fake.on_run_finished(A)
    assert (fake.started, fake.finished, fake.ticks) == (True, [A], 3)
    assert (fake.resident_seat, fake.resident_model) == (B, MODELS[A])
    task = asyncio.create_task(fake.run_forever())
    await fake.stop()
    await asyncio.wait_for(task, 2)


async def test_measured_bounds_replace_the_configured_ones_at_a_switch() -> None:
    tuner = FakeMeasuredResidencyBounds(
        tuned=ResidencyBounds(max_wait_seconds=600.0, min_hold_runs=3)
    )
    rig = await _Rig(tuner=tuner).start()
    await rig.work(A)
    await rig.work(B)
    rig.backlog.forwarded(B, uuid4(), NOW - timedelta(seconds=601))

    await rig.scheduler.on_run_finished(A)
    await rig.scheduler.on_run_finished(A)
    assert rig.scheduler.resident_seat == A
    await rig.scheduler.on_run_finished(A)

    assert rig.scheduler.resident_seat == B
    assert tuner.asked == [MODELS[A]] * 3
