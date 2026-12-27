# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redelivery, abandoned runs and the worktree fence in the seat host (#575)."""

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.loops import (
    FakeLocalRunExecutor,
    InMemoryLoopMeasurementLog,
    InMemoryRunResultStore,
    InMemoryWorktreeFence,
)
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.models.run_supersede import RunSupersede
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.repositories.interfaces.worktree_fence_interface import (
    WorktreeFenceInterface,
)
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
    fence: WorktreeFenceInterface | None = None,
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
        config=LoopConfig(),
        environ=environ or {},
        clock=clock,
        instance="host-1",
        measurements=measurements,
        prefetch=prefetch,
        fence=fence,
    )


async def _rig(
    *,
    executor: FakeLocalRunExecutor | None = None,
    results: InMemoryRunResultStore | None = None,
    loop_id: Loop = LOOP,
    seat: str = SEAT,
    model: str | None = MODEL,
    environ: Mapping[str, str] | None = None,
    fence: WorktreeFenceInterface | None = None,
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
        fence=fence,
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


async def _running(rig: _Rig, request: RunRequest) -> "asyncio.Task[None]":
    task = asyncio.create_task(_submit(rig, request))
    for _ in range(200):
        if rig.executor.runs:
            return task
        await asyncio.sleep(0.01)
    raise AssertionError("the run never started")


def _run_dir(request: RunRequest, meta: str | None) -> Path:
    assert request.run_dir is not None
    run_dir = Path(request.cwd) / request.run_dir
    run_dir.mkdir(parents=True)
    if meta is not None:
        (run_dir / "meta.json").write_text(meta)
    return run_dir


async def test_a_redelivered_active_run_starts_nothing(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(hang=True))
    request = _request(tmp_path)
    task = await _running(rig, request)
    await rig.amqp.close()
    await rig.amqp.connect()
    redelivery = await rig.amqp.get(rig.queue)
    assert redelivery is not None and redelivery.delivery_count == 1

    await rig.host.handle(redelivery)

    assert len(rig.executor.starts) == 1
    rig.executor.runs[0].finish(0)
    await task
    accepted, result = await _replies(rig)
    assert isinstance(accepted, RunAccepted) and isinstance(result, RunResult)
    assert (result.status, result.exit_code) == (RunStatus.EXITED, 0)
    assert await redelivery.complete() is False


@pytest.mark.parametrize("meta", ['{"status": "running"}', None, '["x"]'])
async def test_a_non_terminal_run_dir_is_abandoned_and_persisted(
    tmp_path: Path, meta: str | None
) -> None:
    rig = await _rig()
    request = _request(tmp_path, run_dir=".run/r1")
    _run_dir(request, meta)

    await _submit(rig, request)

    result = await _only_result(rig)
    detail = "run directory left non-terminal by a previous service instance"
    assert (result.status, result.detail) == (RunStatus.ABANDONED, detail)
    assert rig.results.read(request.cwd, request.run_id) == result
    assert rig.executor.starts == []
    last = rig.measurements.records[-1]
    assert (last.subject, last.outcome) == (MeasurementSubject.REJECT, detail)


@pytest.mark.parametrize("meta", ['{"status": "finished"}', None])
async def test_a_terminal_or_absent_run_dir_runs_normally(tmp_path: Path, meta: str | None) -> None:
    rig = await _rig()
    request = _request(tmp_path, run_dir=".run/r1")
    if meta is not None:
        _run_dir(request, meta)

    await _submit(rig, request)

    assert len(rig.executor.starts) == 1


async def test_an_attempt_below_the_high_water_is_superseded_and_persisted(
    tmp_path: Path,
) -> None:
    rig = await _rig()
    request = _request(tmp_path, supersedes=RunSupersede(key="job-1", attempt=1))
    (Path(request.cwd) / ".vibey").mkdir()
    (Path(request.cwd) / ".vibey" / "supersede.json").write_text('{"job-1": 2}')

    await _submit(rig, request)
    first = await _only_result(rig)
    await _submit(rig, request)

    detail = "superseded: attempt 1 is below the worktree's high-water mark"
    assert (first.status, first.detail) == (RunStatus.SUPERSEDED, detail)
    assert await _only_result(rig) == first
    assert rig.executor.starts == []
    assert rig.measurements.records[-1].subject is MeasurementSubject.REJECT


async def test_a_lower_attempt_is_stopped_across_loops(tmp_path: Path) -> None:
    sovereign = await _rig(executor=FakeLocalRunExecutor(hang=True))
    first = _request(tmp_path, supersedes=RunSupersede(key="job-1", attempt=0), run_dir=".run/r0")
    task = await _running(sovereign, first)
    paid = await _rig(loop_id=Loop.PAIDLOOP, seat="claudeloop", model=None)
    successor = _request(
        tmp_path,
        loop_id=Loop.PAIDLOOP,
        engine_id="claudeloop",
        supersedes=RunSupersede(key="job-1", attempt=1),
    )

    await _submit(paid, successor)

    result = await _only_result(paid)
    assert result.status is RunStatus.REJECTED
    assert result.detail == f"worktree busy: superseding {first.run_id}"
    assert paid.results.read(successor.cwd, successor.run_id) is None
    assert len(list((Path(first.cwd) / ".run/r0").glob("control/inbox/*-stop.json"))) == 1
    sovereign.executor.runs[0].finish(0)
    await task


@pytest.mark.parametrize("supersedes", [RunSupersede(key="job-2", attempt=0), None])
async def test_another_key_on_a_busy_worktree_is_rejected(
    tmp_path: Path, supersedes: RunSupersede | None
) -> None:
    busy = await _rig(executor=FakeLocalRunExecutor(hang=True))
    task = await _running(busy, _request(tmp_path, supersedes=RunSupersede(key="job-1", attempt=0)))
    other = await _rig()

    await _submit(other, _request(tmp_path, supersedes=supersedes))

    result = await _only_result(other)
    assert (result.status, result.detail) == (RunStatus.REJECTED, "worktree busy")
    busy.executor.runs[0].finish(0)
    await task


@pytest.mark.parametrize(
    ("executor", "deadline"),
    [
        (FakeLocalRunExecutor, 60),
        (partial(FakeLocalRunExecutor, start_error=OSError("gone")), 60),
        (partial(FakeLocalRunExecutor, hang=True), 1),
    ],
)
async def test_the_lock_is_released_after_every_ending(
    tmp_path: Path, executor: Callable[[], FakeLocalRunExecutor], deadline: int
) -> None:
    rig = await _rig(executor=executor())
    request = _request(tmp_path, deadline_seconds=deadline)

    await _submit(rig, request)

    assert not (Path(request.cwd) / ".vibey" / "run.lock").exists()


async def test_an_injected_fence_is_used(tmp_path: Path) -> None:
    fence = InMemoryWorktreeFence()
    rig = await _rig(fence=fence)
    request = _request(tmp_path, supersedes=RunSupersede(key="job-1", attempt=3))

    await _submit(rig, request)

    assert fence.holders == {}
    assert fence.high_water(Path(request.cwd), "job-1") == 3
    assert not (Path(request.cwd) / ".vibey").exists()
