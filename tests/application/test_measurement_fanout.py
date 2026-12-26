# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The measurement ports, their fan-out, sampling and fakes (#643, sub-doctrine 8.g)."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from tests.fakes.measurement import InMemoryMeasurements, ScriptedMeasurementSource
from vibey.application.engine.services.interfaces.measurement_fan_out_interface import (
    MeasurementFanOutInterface,
)
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.application.engine.services.interfaces.measurement_sampling_interface import (
    MeasurementSamplingInterface,
)
from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)
from vibey.application.engine.services.measurement_fan_out import MeasurementFanOut
from vibey.application.engine.services.measurement_sampling import MeasurementSampling
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.subject_kind import SubjectKind


def _measurement(kind: SubjectKind = SubjectKind.LANE, name: str = "x") -> Measurement:
    now = datetime(2026, 9, 18, tzinfo=UTC)
    return Measurement(uuid4(), MeasuredSubject(kind, name), MeasuredOutcome.OK, now, now)


class _Noting(InMemoryMeasurements):
    def __init__(self, label: str, log: list[str]) -> None:
        super().__init__()
        self._label, self._log = label, log

    async def record(self, measurement: Measurement) -> None:
        await super().record(measurement)
        self._log.append(self._label)


async def test_fan_out_records_to_every_sink_in_order() -> None:
    log: list[str] = []
    first, second = _Noting("first", log), _Noting("second", log)
    measurement = _measurement()
    await MeasurementFanOut([first, second]).record(measurement)
    assert first.recorded == second.recorded == [measurement]
    assert log == ["first", "second"]


async def test_a_failing_sink_stops_the_fan_out_and_reaches_the_caller() -> None:
    first, second = InMemoryMeasurements(), InMemoryMeasurements()
    first.fail_next(RuntimeError("down"))
    with pytest.raises(RuntimeError, match="down"):
        await MeasurementFanOut([first, second]).record(_measurement())
    assert first.recorded == second.recorded == []


def test_a_fan_out_needs_a_sink_and_refuses_to_nest() -> None:
    with pytest.raises(ValueError, match="at least one sink"):
        MeasurementFanOut(())
    inner = MeasurementFanOut([InMemoryMeasurements()])
    with pytest.raises(ValueError, match="cannot nest"):
        MeasurementFanOut([inner])
    assert isinstance(inner.sinks, tuple)


def test_the_classes_satisfy_their_interfaces() -> None:
    fan_out = MeasurementFanOut([InMemoryMeasurements()])
    assert isinstance(fan_out, MeasurementPortInterface)
    assert isinstance(fan_out, MeasurementFanOutInterface)
    assert isinstance(MeasurementSampling(fan_out), MeasurementSamplingInterface)
    assert isinstance(ScriptedMeasurementSource("s"), MeasurementSourceInterface)


async def test_in_memory_measurements_filters_by_kind_and_name() -> None:
    sink = InMemoryMeasurements()
    lane, queue = _measurement(), _measurement(SubjectKind.QUEUE, "jobs")
    sink.fail_next(RuntimeError("once"))
    with pytest.raises(RuntimeError):
        await sink.record(lane)
    await sink.record(lane)
    await sink.record(queue)
    assert sink.of(SubjectKind.QUEUE) == (queue,)
    assert sink.named("x") == (lane,)


async def test_scripted_source_replays_batches_then_raises_then_runs_dry() -> None:
    measurement = _measurement()
    source = ScriptedMeasurementSource("s", [(measurement,), RuntimeError("boom")])
    assert source.name == "s"
    assert await source.collect() == (measurement,)
    with pytest.raises(RuntimeError, match="boom"):
        await source.collect()
    assert await source.collect() == ()
    assert source.calls == 3


async def test_sampling_records_what_a_source_collects() -> None:
    sink = InMemoryMeasurements()
    batch = (_measurement(), _measurement())
    source = ScriptedMeasurementSource("s", [batch])
    sampling = MeasurementSampling(sink)
    assert await sampling.sample(source) == 2
    assert await sampling.sample(source) == 0
    assert tuple(sink.recorded) == batch
