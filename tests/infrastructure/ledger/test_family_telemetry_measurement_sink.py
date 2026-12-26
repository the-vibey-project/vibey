# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measurements reach the family's telemetry beside the ledger (#656)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from tests.fakes.measurement import RecordingCounters, RecordingSpans
from tests.fakes.surface_lanes import RecordingLatencyRecorder
from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.services.family_telemetry_measurement_sink import (
    FamilyTelemetryMeasurementSink,
)
from vibey.infrastructure.engine.services.interfaces.family_telemetry_measurement_sink_interface import (
    FamilyTelemetryMeasurementSinkInterface,
)

_STARTED = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def _measurement(outcome: MeasuredOutcome = MeasuredOutcome.OK) -> Measurement:
    return Measurement(
        measurement_id=uuid4(),
        subject=MeasuredSubject(SubjectKind.QUEUE, "job"),
        outcome=outcome,
        started_at=_STARTED,
        ended_at=_STARTED + timedelta(seconds=2),
        readings=(Reading(Metric.LATENCY_SECONDS, 2.0), Reading(Metric.COUNT, 3.0)),
        instance="w1",
    )


async def test_latencies_and_the_outcome_are_recorded() -> None:
    latency, counters = RecordingLatencyRecorder(), RecordingCounters()

    await FamilyTelemetryMeasurementSink(latency=latency, counters=counters).record(_measurement())

    assert latency.recorded == [("vibey.measure.queue.job.latency_seconds", 2.0, False)]
    assert counters.counter_snapshot() == {"vibey.measure.queue.job.outcome.ok": 1}


async def test_a_failed_outcome_marks_its_latencies_as_errors() -> None:
    latency = RecordingLatencyRecorder()
    sink = FamilyTelemetryMeasurementSink(latency=latency, counters=RecordingCounters())

    await sink.record(_measurement(MeasuredOutcome.REJECTED))

    assert latency.recorded[0][2] is True


async def test_a_span_carries_the_readings_and_is_ended() -> None:
    spans = RecordingSpans()
    sink = FamilyTelemetryMeasurementSink(
        latency=RecordingLatencyRecorder(), counters=RecordingCounters(), spans=spans
    )
    measurement = _measurement()

    await sink.record(measurement)

    (span,) = spans.spans
    attributes: dict[str, Any] = span.attributes
    assert span.name == "vibey.measure.queue"
    assert attributes["vibey.measurement_id"] == str(measurement.measurement_id)
    assert attributes["vibey.reading.count"] == 3.0
    assert attributes["vibey.instance"] == "w1"
    assert span.ended


async def test_no_tracer_means_no_span_to_end() -> None:
    spans, counters = RecordingSpans(configured=False), RecordingCounters()
    sink = FamilyTelemetryMeasurementSink(
        latency=RecordingLatencyRecorder(), counters=counters, spans=spans
    )

    await sink.record(_measurement())

    assert spans.spans == []
    assert counters.counter_snapshot() == {"vibey.measure.queue.job.outcome.ok": 1}


def test_the_sink_satisfies_its_interfaces() -> None:
    sink = FamilyTelemetryMeasurementSink()

    assert isinstance(sink, FamilyTelemetryMeasurementSinkInterface)
    assert isinstance(sink, MeasurementPortInterface)
