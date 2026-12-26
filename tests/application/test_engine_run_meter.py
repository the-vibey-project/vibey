# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every BUILD engine run is measured (vibey#654, 8.g)."""

from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from tests.application.fakes import make_job
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryMeasurements
from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.engine_event import EngineEvent
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.run_handle import RunHandle
from vibey.application.engine.services.engine_run_meter import EngineRunMeter
from vibey.application.engine.services.interfaces.engine_run_meter_interface import (
    EngineRunMeterInterface,
)
from vibey.application.engine.services.run_outcome import RunOutcome
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)

DESCRIPTOR = ClaudeloopLocalDescriptors.CLAUDELOOP
START = datetime(2026, 1, 1, tzinfo=UTC)


def _turn(**payload: object) -> EngineEvent:
    return EngineEvent(kind=EventKind.TURN_COMPLETED.value, at=START, payload=payload)


def _verdict() -> EngineEvent:
    return EngineEvent(kind=EventKind.VERDICT_RENDERED.value, at=START, payload={"complete": True})


class _Engine:
    """Yields the given events, advancing the clock ten seconds before it ends."""

    descriptor = DESCRIPTOR

    def __init__(self, clock: FakeClock, *events: EngineEvent) -> None:
        self._clock, self._events = clock, events

    async def tail(self, handle: RunHandle) -> AsyncIterator[EngineEvent]:
        for event in self._events:
            yield event
        self._clock.advance(timedelta(seconds=10))


class _FailingSink:
    async def record(self, measurement: Measurement) -> None:
        raise OSError("sink down")


def _job() -> JobRecord:
    return replace(make_job(uuid4()), kind="build.implement", phase=Phase.BUILD, cycle=2)


def _handle() -> RunHandle:
    return RunHandle(
        run_id=uuid4(), engine_id=DESCRIPTOR.engine_id, run_dir=Path("/tmp/unused"), pid=None
    )


async def _measure(*events: EngineEvent) -> tuple[Measurement, ...]:
    clock, sink = FakeClock(START), InMemoryMeasurements()
    await RunOutcome.run_and_record(
        _Engine(clock, *events),  # type: ignore[arg-type]
        LedgerViews.build(InMemoryLedgerRepository(None)),
        job=_job(),
        handle=_handle(),
        measurements=sink,
        clock=clock,
    )
    return tuple(sink.recorded)


async def test_a_completed_run_records_a_loop_and_a_model_measurement() -> None:
    clock, sink, job, handle = FakeClock(START), InMemoryMeasurements(), _job(), _handle()
    engine = _Engine(
        clock,
        _turn(input_tokens=10, output_tokens=5, cost_usd=0.01, model="claude-x"),
        _turn(input_tokens=20, output_tokens=15, cost_usd=0.02, model="claude-x"),
        _verdict(),
    )

    await RunOutcome.run_and_record(
        engine,  # type: ignore[arg-type]
        LedgerViews.build(InMemoryLedgerRepository(None)),
        job=job,
        handle=handle,
        measurements=sink,
        clock=clock,
    )

    loop, model = sink.recorded
    assert (loop.subject.kind, loop.subject.name) == (SubjectKind.LOOP, "claudeloop")
    assert (model.subject.kind, model.subject.name) == (SubjectKind.MODEL, "claude-x")
    assert loop.by_metric == {
        Metric.TURNS: 2,
        Metric.INPUT_TOKENS: 30,
        Metric.OUTPUT_TOKENS: 20,
        Metric.COST_USD: pytest.approx(0.03),
        Metric.LATENCY_SECONDS: 10.0,
        Metric.TOKENS_PER_SECOND: 2.0,
    }
    assert model.by_metric == {
        Metric.TURNS: 2,
        Metric.INPUT_TOKENS: 30,
        Metric.OUTPUT_TOKENS: 20,
        Metric.TOKENS_PER_SECOND: 2.0,
    }
    assert (model.detail, loop.detail) == ("via claudeloop", "")
    for measured in (loop, model):
        assert measured.outcome is MeasuredOutcome.OK
        assert measured.causation_id == handle.run_id
        assert measured.scope is not None
        assert (measured.scope.project_id, measured.scope.cycle) == (job.project_id, 2)
        assert (measured.scope.phase, measured.scope.job_id) == (Phase.BUILD, job.id)
    assert loop.measurement_id != model.measurement_id


async def test_a_capacity_rejection_outranks_a_completion_claim() -> None:
    rejected = EngineEvent(
        kind=EventKind.CAPACITY_REJECTED.value,
        at=START,
        payload={"capacity_state": "window_exhausted"},
    )

    (loop,) = await _measure(rejected, _verdict())

    assert (loop.outcome, loop.detail) == (MeasuredOutcome.REJECTED, "window_exhausted")


@pytest.mark.parametrize(
    ("outcome", "expected", "detail"),
    [
        (RunOutcome(False, False, exit_code=75), "cancelled", "wind-down (exit 75)"),
        (RunOutcome(False, False, exit_code=1), "failed", "exit 1"),
        (RunOutcome(False, False), "failed", "incomplete"),
        (RunOutcome(False, True), "rejected", "capacity rejected"),
        (
            RunOutcome(True, False, timed_out_after=timedelta(minutes=30)),
            "timed_out",
            "stopped after 30 minutes",
        ),
        (
            RunOutcome(True, True, timed_out_after=timedelta(minutes=1)),
            "rejected",
            "capacity rejected",
        ),
        (
            RunOutcome(False, True, capacity_state="x" * 600),
            "rejected",
            "x" * 500,
        ),
    ],
)
def test_the_outcome_ladder(outcome: RunOutcome, expected: str, detail: str) -> None:
    meter = EngineRunMeter(engine_id=DESCRIPTOR.engine_id, started_at=START)

    (loop,) = meter.measurements(outcome=outcome, job=_job(), run_id=uuid4(), ended_at=START)

    assert (str(loop.outcome), loop.detail) == (expected, detail)


@pytest.mark.parametrize("bad", [True, -1, "3", float("inf"), float("nan"), None])
def test_malformed_turn_payload_values_are_skipped(bad: object) -> None:
    # Fed to the meter directly: a ledger's JSON column refuses `inf` and `nan` itself.
    meter = EngineRunMeter(engine_id=DESCRIPTOR.engine_id, started_at=START)
    meter.observe(_turn(input_tokens=bad, output_tokens=bad, cost_usd=bad))

    (loop,) = meter.measurements(
        outcome=RunOutcome(True, False), job=_job(), run_id=uuid4(), ended_at=START
    )

    assert loop.by_metric[Metric.TURNS] == 1
    assert loop.by_metric[Metric.INPUT_TOKENS] == 0
    assert Metric.COST_USD not in loop.by_metric
    assert Metric.TOKENS_PER_SECOND not in loop.by_metric


@pytest.mark.parametrize("model", [None, "", "  ", 3, "a\nb", "m" * 201])
async def test_no_usable_model_name_means_no_model_measurement(model: object) -> None:
    assert len(await _measure(_turn(model=model))) == 1


async def test_nested_usage_is_ignored_not_misread() -> None:
    (loop,) = await _measure(_turn(usage={"input_tokens": 9, "output_tokens": 9}))

    assert loop.by_metric[Metric.INPUT_TOKENS] == 0


def test_a_clock_that_steps_back_records_no_latency_instead_of_failing_the_run() -> None:
    meter = EngineRunMeter(engine_id=DESCRIPTOR.engine_id, started_at=START)
    meter.observe(_turn(output_tokens=4))

    (loop,) = meter.measurements(
        outcome=RunOutcome(True, False),
        job=_job(),
        run_id=uuid4(),
        ended_at=START - timedelta(seconds=1),
        ids=lambda: UUID(int=1),
    )

    assert loop.ended_at == loop.started_at
    assert loop.by_metric[Metric.LATENCY_SECONDS] == 0
    assert Metric.TOKENS_PER_SECOND not in loop.by_metric


def test_an_unknown_job_phase_is_refused() -> None:
    meter = EngineRunMeter(engine_id=DESCRIPTOR.engine_id, started_at=START)

    with pytest.raises(ValueError, match="does not know"):
        meter.measurements(
            outcome=RunOutcome(True, False),
            job=replace(_job(), phase="phase_from_the_future"),  # type: ignore[arg-type]
            run_id=uuid4(),
            ended_at=START,
        )


async def test_a_measured_run_without_a_clock_is_refused_before_it_starts() -> None:
    with pytest.raises(ValueError, match="a measured run needs a clock"):
        await RunOutcome.run_and_record(
            _Engine(FakeClock(START)),  # type: ignore[arg-type]
            LedgerViews.build(InMemoryLedgerRepository(None)),
            job=_job(),
            handle=_handle(),
            measurements=InMemoryMeasurements(),
        )


async def test_a_sink_failure_propagates_after_the_run_finished() -> None:
    clock = FakeClock(START)

    with pytest.raises(OSError, match="sink down"):
        await RunOutcome.run_and_record(
            _Engine(clock),  # type: ignore[arg-type]
            LedgerViews.build(InMemoryLedgerRepository(None)),
            job=_job(),
            handle=_handle(),
            measurements=_FailingSink(),
            clock=clock,
        )


def test_the_meter_satisfies_its_interface() -> None:
    meter = EngineRunMeter(engine_id=DESCRIPTOR.engine_id, started_at=START)

    assert isinstance(meter, EngineRunMeterInterface)
