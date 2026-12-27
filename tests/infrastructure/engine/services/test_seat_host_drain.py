# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Progress, control and the drain of a seat host (#576)."""

import asyncio
import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.loops import (
    FakeLocalRunExecutor,
    FakeSeatHost,
    InMemoryLoopMeasurementLog,
    InMemoryRunResultStore,
)
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.models.run_supersede import RunSupersede
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.progress_pump_interface import (
    ProgressPumpInterface,
)
from vibey.infrastructure.engine.services.interfaces.seat_host_interface import (
    SeatHostInterface,
)
from vibey.infrastructure.engine.services.progress_pump import ProgressPump
from vibey.infrastructure.engine.services.seat_host import SeatHost

NOW = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
SEAT = "gpt-oss-20b"
MODEL = "gpt-oss:20b"
REPLIES = "caller.replies"
ENGINE = "gptossloop"
LOOP = Loop.SOVEREIGNLOOP


class _Clock:
    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    def now(self) -> datetime:
        return self.instant


@dataclass
class _Rig:
    amqp: InMemoryAmqpClient
    host: SeatHost
    executor: FakeLocalRunExecutor
    results: InMemoryRunResultStore
    measurements: InMemoryLoopMeasurementLog
    clock: _Clock
    names: RunQueueNames
    codec: RunProtocolCodec

    @property
    def queue(self) -> str:
        return self.names.seat_queue(self.host.loop_id, self.host.seat)


def _host(
    amqp: InMemoryAmqpClient,
    *,
    executor: FakeLocalRunExecutor,
    results: InMemoryRunResultStore,
    measurements: InMemoryLoopMeasurementLog,
    clock: _Clock,
    loop_id: Loop = LOOP,
    seat: str = SEAT,
    model: str | None = MODEL,
    environ: Mapping[str, str] | None = None,
    prefetch: int = 1,
    config: LoopConfig | None = None,
) -> SeatHost:
    return SeatHost(
        loop_id=loop_id,
        seat=seat,
        model=model,
        amqp=amqp,
        names=RunQueueNames(),
        codec=RunProtocolCodec(),
        executor=executor,
        results=results,
        config=config or LoopConfig(),
        progress_interval_seconds=0.01,
        environ=environ or {},
        clock=clock,
        instance="host-1",
        measurements=measurements,
        prefetch=prefetch,
    )


async def _rig(
    *,
    executor: FakeLocalRunExecutor | None = None,
    results: InMemoryRunResultStore | None = None,
    loop_id: Loop = LOOP,
    seat: str = SEAT,
    model: str | None = MODEL,
    environ: Mapping[str, str] | None = None,
    config: LoopConfig | None = None,
) -> _Rig:
    amqp = InMemoryAmqpClient()
    await amqp.connect()
    await amqp.declare_queue(REPLIES)
    clock = _Clock(NOW)
    executor = executor or FakeLocalRunExecutor()
    results = results or InMemoryRunResultStore()
    measurements = InMemoryLoopMeasurementLog()
    host = _host(
        amqp,
        executor=executor,
        results=results,
        measurements=measurements,
        clock=clock,
        loop_id=loop_id,
        seat=seat,
        model=model,
        environ=environ,
        config=config,
    )
    await host.start()
    return _Rig(
        amqp, host, executor, results, measurements, clock, RunQueueNames(), RunProtocolCodec()
    )


def _request(tmp_path: Path, **overrides: object) -> RunRequest:
    cwd = tmp_path / "wt"
    cwd.mkdir(exist_ok=True)
    fields: dict[str, object] = {
        "run_id": uuid4(),
        "loop_id": LOOP,
        "engine_id": ENGINE,
        "route_id": None,
        "model_pin": None,
        "purpose": RunPurpose.RUN,
        "args": ("run", "plan.md"),
        "cwd": str(cwd),
        "run_dir": None,
        "supersedes": None,
        "deadline_seconds": 60,
        "start_by": NOW + timedelta(minutes=5),
        "capture_output": False,
        "requested_at": NOW - timedelta(seconds=3),
        "caller": "test",
    }
    fields.update(overrides)
    return RunRequest(**fields)  # type: ignore[arg-type]


async def _send(rig: _Rig, body: bytes, *, reply_to: str | None = REPLIES) -> None:
    await rig.amqp.publish(
        rig.names.runs_exchange(),
        rig.names.seat_key(rig.host.loop_id, rig.host.seat),
        body,
        AmqpProperties(message_id=str(uuid4()), reply_to=reply_to),
    )


async def _submit(rig: _Rig, request: RunRequest, *, reply_to: str | None = REPLIES) -> None:
    await _send(rig, rig.codec.to_bytes(request), reply_to=reply_to)


async def _replies(rig: _Rig) -> list[object]:
    messages: list[object] = []
    while (delivery := await rig.amqp.get(REPLIES)) is not None:
        messages.append(rig.codec.from_bytes(delivery.body))
        await delivery.complete()
    return messages


async def _only_result(rig: _Rig) -> RunResult:
    [result] = await _replies(rig)
    assert isinstance(result, RunResult)
    return result


async def _running(rig: _Rig, request: RunRequest, runs: int = 1) -> "asyncio.Task[None]":
    task = asyncio.create_task(_submit(rig, request))
    for _ in range(200):
        if len(rig.executor.runs) >= runs:
            return task
        await asyncio.sleep(0.01)
    raise AssertionError("the run never started")


def _progress(rig: _Rig) -> list[RunProgress]:
    messages = (rig.codec.from_bytes(body) for _, _, body, _ in rig.amqp.published)
    return [message for message in messages if isinstance(message, RunProgress)]


async def test_progress_lines_are_published_in_order_from_seq_1(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(hang=True))
    request = _request(tmp_path, run_dir=".run/r1")
    task = await _running(rig, request)
    run_dir = Path(request.cwd) / ".run/r1"
    run_dir.mkdir(parents=True)
    events = run_dir / "events.jsonl"
    events.write_bytes(b'{"n": 1}\n{"n": 2}\n')
    for _ in range(200):
        if len(_progress(rig)) >= 2:
            break
        await asyncio.sleep(0.01)
    with events.open("ab") as handle:
        handle.write(b'{"n": 3}')
    await asyncio.sleep(0.05)
    assert len(_progress(rig)) == 2
    with events.open("ab") as handle:
        handle.write(b"\n")
    rig.executor.runs[0].finish(0)
    await task

    accepted, *lines, result = await _replies(rig)
    assert isinstance(accepted, RunAccepted) and isinstance(result, RunResult)
    assert [(line.seq, line.line) for line in lines if isinstance(line, RunProgress)] == [
        (1, '{"n": 1}'),
        (2, '{"n": 2}'),
        (3, '{"n": 3}'),
    ]


@pytest.mark.parametrize(("publish", "events"), [(False, True), (True, False)])
async def test_no_progress_when_disabled_or_without_a_file(
    tmp_path: Path, publish: bool, events: bool
) -> None:
    rig = await _rig(config=dataclasses.replace(LoopConfig(), publish_progress=publish))
    request = _request(tmp_path, run_dir=".run/r1")
    run_dir = Path(request.cwd) / ".run/r1"
    run_dir.mkdir(parents=True)
    (run_dir / "meta.json").write_text('{"status": "finished"}')
    if events:
        (run_dir / "events.jsonl").write_text("a\nb\n")

    await _submit(rig, request)

    accepted, result = await _replies(rig)
    assert isinstance(accepted, RunAccepted) and isinstance(result, RunResult)


async def test_busy_and_active_run_ids_follow_the_run(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(hang=True))
    assert (rig.host.busy, rig.host.active_run_ids()) == (False, ())
    request = _request(tmp_path, run_dir=".run/r1")
    task = await _running(rig, request)

    assert (rig.host.busy, rig.host.active_run_ids()) == (True, (request.run_id,))
    assert rig.host.control(request.run_id, RunControlCommand.PROMPT_NOW, "hi") is True
    assert rig.host.control(uuid4(), RunControlCommand.STOP, None) is False
    assert rig.executor.runs[0].controls == [(RunControlCommand.PROMPT_NOW, "hi")]

    rig.executor.runs[0].finish(0)
    await task
    assert (rig.host.busy, rig.host.active_run_ids()) == (False, ())


async def test_stop_lower_attempts_stops_only_lower_attempts_of_the_key(
    tmp_path: Path,
) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(hang=True))
    request = _request(tmp_path, supersedes=RunSupersede(key="job-1", attempt=0))
    task = await _running(rig, request)

    assert rig.host.stop_lower_attempts("job-1", 0) == ()
    assert rig.host.stop_lower_attempts("job-2", 5) == ()
    assert rig.host.stop_lower_attempts("job-1", 1) == (request.run_id,)
    assert rig.executor.runs[0].controls == [(RunControlCommand.STOP, None)]
    rig.executor.runs[0].finish(0)
    await task

    second = await _running(rig, _request(tmp_path), runs=2)
    assert rig.host.stop_lower_attempts("job-1", 9) == ()
    assert rig.executor.runs[1].controls == []
    rig.executor.runs[1].finish(0)
    await second


async def test_on_run_finished_is_awaited_after_the_run_left_busy(tmp_path: Path) -> None:
    rig = await _rig()
    seen: list[tuple[str, bool]] = []

    async def finished(seat: str) -> None:
        seen.append((seat, rig.host.busy))

    rig.host.set_on_run_finished(finished)
    await _submit(rig, _request(tmp_path))
    await _submit(rig, _request(tmp_path, start_by=NOW - timedelta(seconds=1)))
    rig.host.set_on_run_finished(None)
    await _submit(rig, _request(tmp_path))

    assert seen == [(SEAT, False)]


async def test_drain_lets_a_run_that_ends_within_grace_end_normally(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(hang=True))
    task = await _running(rig, _request(tmp_path))
    asyncio.get_running_loop().call_later(0.05, rig.executor.runs[0].finish, 0)

    await rig.host.stop(2.0)
    await task

    _, result = await _replies(rig)
    assert isinstance(result, RunResult)
    assert (result.status, result.exit_code) == (RunStatus.EXITED, 0)
    assert rig.host.consuming is False


async def test_drain_abandons_runs_still_going_after_grace(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(hang=True))
    request = _request(tmp_path)
    task = await _running(rig, request)

    await rig.host.stop(0.05)
    await task

    _, result = await _replies(rig)
    assert isinstance(result, RunResult)
    assert (result.status, result.exit_code, result.detail) == (
        RunStatus.ABANDONED,
        -9,
        "the seat host stopped before the run finished",
    )
    assert rig.results.read(request.cwd, request.run_id) == result
    assert rig.executor.runs[0].stops == [30.0]
    assert rig.measurements.records[-1].outcome == "abandoned:-9"
    await _submit(rig, _request(tmp_path))
    assert await rig.amqp.queue_depth(rig.queue) == 1


async def test_the_pump_and_the_fake_seat_host_satisfy_their_interfaces(
    tmp_path: Path,
) -> None:
    async def publish(progress: RunProgress) -> None:
        raise AssertionError("nothing to publish")

    pump = ProgressPump(
        path=tmp_path / "none", publish=publish, run_id=uuid4(), interval_seconds=0.01
    )
    assert isinstance(pump, ProgressPumpInterface)
    await pump.pump_once()

    fake = FakeSeatHost()
    assert isinstance(fake, SeatHostInterface)
    run_id, seen = uuid4(), []
    fake.busy = True
    fake.active.append(run_id)
    assert (fake.busy, fake.active_run_ids()) == (True, (run_id,))
    assert fake.control(run_id, RunControlCommand.STOP, None) is True
    assert fake.control(uuid4(), RunControlCommand.STOP, None) is False
    assert fake.stop_lower_attempts("job-1", 2) == (run_id,)
    assert (len(fake.controls), fake.lower_attempt_stops) == (2, [("job-1", 2)])

    async def finished(seat: str) -> None:
        seen.append(seat)

    await fake.finish_run()
    fake.set_on_run_finished(finished)
    await fake.finish_run()
    await fake.stop(1.0)
    assert (seen, fake.busy, fake.stops, fake.consuming) == ([SEAT], False, [1.0], False)
