# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A seat host runs what arrives on its model's queue and answers the caller (#573)."""

import asyncio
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
from vibey.domain.engine.models.loop_instance_refused import LoopInstanceRefused
from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.run_protocol_codec import RunProtocolCodec
from vibey.domain.engine.services.run_queue_names import RunQueueNames
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.services.interfaces.seat_host_interface import (
    SeatHostInterface,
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
    )


async def _rig(
    *,
    executor: FakeLocalRunExecutor | None = None,
    results: InMemoryRunResultStore | None = None,
    loop_id: Loop = LOOP,
    seat: str = SEAT,
    model: str | None = MODEL,
    environ: Mapping[str, str] | None = None,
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


async def test_declare_creates_the_seat_queue_and_its_dead_queue() -> None:
    rig = await _rig()
    key = rig.names.seat_key(LOOP, SEAT)
    arguments = rig.names.queue_arguments(
        dead_key=key, delivery_limit=3, consumer_timeout_seconds=21600
    )

    assert await rig.amqp.declare_queue(rig.queue, arguments=arguments) == rig.queue
    dead = rig.names.seat_dead_queue(LOOP, SEAT)
    assert await rig.amqp.declare_queue(dead, arguments={"x-queue-type": "quorum"}) == dead
    assert rig.host.consuming is True


async def test_a_second_host_for_the_same_seat_is_refused_citing_8c() -> None:
    rig = await _rig()
    second = _host(
        rig.amqp,
        executor=rig.executor,
        results=rig.results,
        measurements=rig.measurements,
        clock=rig.clock,
    )

    with pytest.raises(LoopInstanceRefused) as refused:
        await second.start()

    assert refused.value.queue == rig.queue
    assert str(refused.value).endswith("sub-doctrine 8.c runs a single instance per model")
    assert second.consuming is False


async def test_runs_a_request_and_replies_accepted_then_result(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(meta_status="finished"))
    request = _request(tmp_path)

    await _submit(rig, request)

    accepted, result = await _replies(rig)
    assert isinstance(accepted, RunAccepted) and isinstance(result, RunResult)
    assert (accepted.seat, accepted.model, accepted.instance, accepted.pid) == (
        SEAT,
        MODEL,
        "host-1",
        4242,
    )
    assert accepted.queued_seconds == 3.0
    assert (result.status, result.exit_code, result.meta_status) == (
        RunStatus.EXITED,
        0,
        "finished",
    )
    assert rig.results.read(request.cwd, request.run_id) == result
    assert await rig.amqp.get(rig.queue) is None
    last = rig.measurements.records[-1]
    assert (last.subject, last.outcome, last.waited_seconds) == (
        MeasurementSubject.RUN,
        "exited:0",
        3.0,
    )


async def test_a_failed_write_publishes_no_result_and_leaves_the_delivery_unacked(
    tmp_path: Path,
) -> None:
    rig = await _rig(results=InMemoryRunResultStore(fail_with=OSError("disk full")))

    with pytest.raises(OSError, match="disk full"):
        await _submit(rig, _request(tmp_path))

    [accepted] = await _replies(rig)
    assert isinstance(accepted, RunAccepted)
    await rig.amqp.close()
    await rig.amqp.connect()
    again = await rig.amqp.get(rig.queue)
    assert again is not None and again.delivery_count == 1


async def test_malformed_or_foreign_messages_are_dead_lettered(tmp_path: Path) -> None:
    rig = await _rig()
    foreign = RunResult(
        run_id=uuid4(),
        status=RunStatus.EXITED,
        exit_code=0,
        meta_status=None,
        started_at=NOW,
        finished_at=NOW,
        detail="",
        stdout=None,
        stderr=None,
        cached_at=None,
    )
    for body in (
        b"not json",
        rig.codec.to_bytes(foreign),
        rig.codec.to_bytes(_request(tmp_path, loop_id=Loop.PAIDLOOP, engine_id="claudeloop")),
    ):
        await _send(rig, body)

    assert await rig.amqp.queue_depth(rig.names.seat_dead_queue(LOOP, SEAT)) == 3
    assert rig.executor.starts == []
    assert await _replies(rig) == []


async def test_a_persisted_result_is_republished_not_rerun(tmp_path: Path) -> None:
    rig = await _rig()
    request = _request(tmp_path)
    stored = RunResult(
        run_id=request.run_id,
        status=RunStatus.EXITED,
        exit_code=0,
        meta_status=None,
        started_at=NOW,
        finished_at=NOW,
        detail="",
        stdout=None,
        stderr=None,
        cached_at=None,
    )
    rig.results.write(request.cwd, stored)

    await _submit(rig, request)

    assert await _replies(rig) == [stored]
    assert rig.executor.starts == []
    assert await rig.amqp.get(rig.queue) is None


async def test_an_unsafe_request_is_rejected_with_the_executors_reason(tmp_path: Path) -> None:
    reason = "cwd /etc is outside the loop root /work"
    rig = await _rig(executor=FakeLocalRunExecutor(reject=reason))
    request = _request(tmp_path)

    await _submit(rig, request)

    result = await _only_result(rig)
    assert (result.status, result.detail) == (RunStatus.REJECTED, reason)
    assert rig.results.read(request.cwd, request.run_id) is None
    last = rig.measurements.records[-1]
    assert (last.subject, last.outcome) == (MeasurementSubject.REJECT, reason)


async def test_a_late_request_is_rejected(tmp_path: Path) -> None:
    rig = await _rig()

    await _submit(rig, _request(tmp_path, start_by=NOW - timedelta(seconds=1)))

    assert (await _only_result(rig)).detail == "not started before start_by"
    assert rig.executor.starts == []


async def test_a_spawn_failure_rejects_the_run(tmp_path: Path) -> None:
    error = FileNotFoundError(2, "No such file or directory", ENGINE)
    rig = await _rig(executor=FakeLocalRunExecutor(start_error=error))

    await _submit(rig, _request(tmp_path))

    result = await _only_result(rig)
    assert result.status is RunStatus.REJECTED
    assert result.detail.startswith("could not start gptossloop: ")


async def test_the_deadline_stops_the_run(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(hang=True))

    await _submit(rig, _request(tmp_path, deadline_seconds=1))

    _, result = await _replies(rig)
    assert isinstance(result, RunResult)
    assert (result.status, result.exit_code) == (RunStatus.DEADLINE_EXCEEDED, None)
    assert result.detail == "run exceeded its deadline of 1s"
    assert rig.executor.runs[0].stops == [30.0]
    assert rig.measurements.records[-1].outcome == "deadline_exceeded:None"


async def test_the_host_returns_exit_78_unchanged(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(exit_code=78))

    await _submit(rig, _request(tmp_path))

    _, result = await _replies(rig)
    assert isinstance(result, RunResult)
    assert (result.status, result.exit_code) == (RunStatus.EXITED, 78)
    assert rig.measurements.records[-1].outcome == "exited:78"


async def test_the_seat_model_always_wins_in_the_run_environment(tmp_path: Path) -> None:
    rig = await _rig(
        environ={"VIBEY_OLLAMA_URL": "http://ollama:11434", "GPTOSSLOOP_MODEL": "other"}
    )

    await _submit(rig, _request(tmp_path))

    assert rig.executor.starts[0][1] == {
        "GPTOSSLOOP_BASE_URL": "http://ollama:11434/v1",
        "GPTOSSLOOP_MODEL": MODEL,
    }


async def test_other_adapters_get_no_model_key_and_paid_seats_no_overlay(
    tmp_path: Path,
) -> None:
    environ = {"VIBEY_OLLAMA_URL": "http://ollama:11434"}
    sovereign = await _rig(environ=environ)
    await _submit(sovereign, _request(tmp_path, engine_id="claudeloop-local"))
    await _submit(sovereign, _request(tmp_path, engine_id="opencode"))
    assert [overlay for _, overlay in sovereign.executor.starts] == [{}, {}]

    paid = await _rig(loop_id=Loop.PAIDLOOP, seat="claudeloop", model=None, environ=environ)
    await _submit(paid, _request(tmp_path, loop_id=Loop.PAIDLOOP, engine_id="claudeloop"))
    assert paid.executor.starts[0][1] == {}


async def test_a_misconfigured_endpoint_rejects_the_run(tmp_path: Path) -> None:
    rig = await _rig(environ={"VIBEY_OLLAMA_URL": "ftp://nope"})

    await _submit(rig, _request(tmp_path))

    result = await _only_result(rig)
    assert result.detail.startswith("loop environment is misconfigured: ")
    assert rig.executor.starts == []


async def test_a_probe_is_run_but_not_persisted(tmp_path: Path) -> None:
    rig = await _rig(executor=FakeLocalRunExecutor(stdout="gptossloop 3.0.0"))

    await _submit(
        rig,
        _request(tmp_path, purpose=RunPurpose.PROBE, args=("--version",), capture_output=True),
    )

    _, result = await _replies(rig)
    assert isinstance(result, RunResult) and result.stdout == "gptossloop 3.0.0"
    assert rig.results.writes == []


async def test_a_request_without_reply_to_still_runs_and_persists(tmp_path: Path) -> None:
    rig = await _rig()
    request = _request(tmp_path)

    await _submit(rig, request, reply_to=None)

    assert await _replies(rig) == []
    assert len(rig.executor.starts) == 1
    assert rig.results.read(request.cwd, request.run_id) is not None
    assert await rig.amqp.get(rig.queue) is None


def test_a_sovereign_host_needs_a_model_and_a_positive_prefetch() -> None:
    def build(**overrides: object) -> SeatHost:
        return _host(
            InMemoryAmqpClient(),
            executor=FakeLocalRunExecutor(),
            results=InMemoryRunResultStore(),
            measurements=InMemoryLoopMeasurementLog(),
            clock=_Clock(NOW),
            **overrides,  # type: ignore[arg-type]
        )

    with pytest.raises(ValueError, match="needs the model"):
        build(model=None)
    with pytest.raises(ValueError, match="prefetch"):
        build(prefetch=0)
    with pytest.raises(ValueError):
        build(seat="probe")


async def test_cancel_stops_consuming_and_consume_resumes(tmp_path: Path) -> None:
    rig = await _rig()
    assert (rig.host.loop_id, rig.host.seat, rig.host.model) == (LOOP, SEAT, MODEL)
    await rig.host.cancel()
    assert rig.host.consuming is False
    await _submit(rig, _request(tmp_path))
    assert await rig.amqp.queue_depth(rig.queue) == 1

    await rig.host.consume()
    await rig.host.consume()
    await asyncio.sleep(0.05)

    assert len(rig.executor.starts) == 1
    await rig.host.cancel()
    await rig.host.cancel()


async def test_the_host_and_its_fake_satisfy_the_interface() -> None:
    rig = await _rig()
    fake = FakeSeatHost(refuse=True)
    assert isinstance(rig.host, SeatHostInterface)
    assert isinstance(fake, SeatHostInterface)
    with pytest.raises(LoopInstanceRefused):
        await fake.start()
    assert fake.calls == ["declare", "consume"]

    working = FakeSeatHost()
    await working.start()
    assert (working.loop_id, working.seat, working.model, working.consuming) == (
        LOOP,
        SEAT,
        MODEL,
        True,
    )
    await working.cancel()
    assert working.consuming is False
