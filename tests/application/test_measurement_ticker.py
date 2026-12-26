# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The worker's one sampling loop over every measurement source (#657)."""

import ast
import asyncio
import inspect
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.measurement import InMemoryMeasurements, ScriptedMeasurementSource
from tests.fakes.observability import RecordingLogger
from vibey.application.engine.services.interfaces.measurement_ticker_interface import (
    MeasurementTickerInterface,
)
from vibey.application.engine.services.measurement_ticker import MeasurementTicker
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.subject_kind import SubjectKind

_NOW = datetime(2026, 12, 1, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return _NOW


def _measurement() -> Measurement:
    return Measurement(
        measurement_id=uuid4(),
        subject=MeasuredSubject(SubjectKind.QUEUE, "job"),
        outcome=MeasuredOutcome.OK,
        started_at=_NOW,
        ended_at=_NOW,
    )


def _ticker(
    sources: tuple[ScriptedMeasurementSource, ...],
    sink: InMemoryMeasurements,
    logger: RecordingLogger | None = None,
    interval_seconds: float = 0.01,
) -> MeasurementTicker:
    return MeasurementTicker(
        sources,
        sink,
        clock=_Clock(),
        interval_seconds=interval_seconds,
        logger=logger or RecordingLogger(),
        instance="w1",
    )


async def test_tick_records_every_batch_and_a_failure_for_a_broken_source() -> None:
    first, second = _measurement(), _measurement()
    sink = InMemoryMeasurements()
    sources = (
        ScriptedMeasurementSource("broken", [RuntimeError("down")]),
        ScriptedMeasurementSource("queue", [(first, second)]),
    )

    recorded = await _ticker(sources, sink).tick()

    assert recorded == 3
    (failed,) = sink.of(SubjectKind.LANE)
    assert failed.subject.name == "measure-source:broken"
    assert failed.outcome is MeasuredOutcome.FAILED
    assert failed.detail == "RuntimeError: down"
    assert failed.instance == "w1"
    assert sink.of(SubjectKind.QUEUE) == (first, second)


async def test_a_failing_sink_reaches_the_caller_of_tick() -> None:
    sink = InMemoryMeasurements()
    sink.fail_next(RuntimeError("full"))
    sources = (ScriptedMeasurementSource("queue", [(_measurement(),)]),)

    with pytest.raises(RuntimeError, match="full"):
        await _ticker(sources, sink).tick()


async def test_run_ticks_until_stopped() -> None:
    source = ScriptedMeasurementSource("queue")
    stop = asyncio.Event()
    task = asyncio.create_task(_ticker((source,), InMemoryMeasurements()).run(stop))

    async with asyncio.timeout(5):
        while source.calls < 2:
            await asyncio.sleep(0.005)
        stop.set()
        await task

    assert source.calls >= 2


async def test_run_logs_a_failed_tick_and_goes_on() -> None:
    sink = InMemoryMeasurements()
    sink.fail_next(RuntimeError("full"))
    source = ScriptedMeasurementSource("queue", [(_measurement(),)])
    logger = RecordingLogger()
    stop = asyncio.Event()
    task = asyncio.create_task(_ticker((source,), sink, logger).run(stop))

    async with asyncio.timeout(5):
        while source.calls < 2:
            await asyncio.sleep(0.005)
        stop.set()
        await task

    (line,) = logger.lines
    assert (line.level, line.event) == ("error", "measurement tick failed")
    assert line.fields == {"error": "RuntimeError: full"}


@pytest.mark.parametrize("seconds", [0.0, -1.0])
def test_a_period_must_be_positive(seconds: float) -> None:
    with pytest.raises(ValueError, match="a measurement period must be positive"):
        _ticker((), InMemoryMeasurements(), interval_seconds=seconds)


def test_the_ticker_satisfies_its_interface() -> None:
    assert isinstance(_ticker((), InMemoryMeasurements()), MeasurementTickerInterface)


def test_the_worker_hosts_the_ticker() -> None:
    tree = ast.parse(Path(inspect.getfile(Main)).read_text(encoding="utf-8"))
    (worker,) = (
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "run_worker"
    )
    calls = [node for node in ast.walk(worker) if isinstance(node, ast.Call)]
    names = [ast.unparse(call.func) for call in calls]
    started = [
        ast.unparse(call.args[0])
        for call in calls
        if ast.unparse(call.func) == "asyncio.create_task"
    ]

    assert "MeasurementTicker" in names
    assert "ticker.run(measure_stop)" in started
