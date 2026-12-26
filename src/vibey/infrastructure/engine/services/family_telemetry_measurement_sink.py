# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Measurements also reach the family's telemetry (8.g, #656): latencies in the family's
histogram, outcomes in its counters and, when asked, one span each."""

from typing import Final

from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measurement import Measurement
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.counters_interface import (
    CountersInterface,
)
from vibey.infrastructure.engine.services.interfaces.family_telemetry_measurement_sink_interface import (
    FamilyTelemetryMeasurementSinkInterface,
)
from vibey.infrastructure.engine.services.interfaces.latency_recorder_interface import (
    LatencyRecorderInterface,
)
from vibey.infrastructure.engine.services.interfaces.span_factory_interface import (
    SpanFactoryInterface,
)
from vibey.infrastructure.engine.services.latency_recorder import LatencyRecorder


class FamilyTelemetryMeasurementSink(FamilyTelemetryMeasurementSinkInterface):
    FAILURES: Final = (
        MeasuredOutcome.FAILED,
        MeasuredOutcome.TIMED_OUT,
        MeasuredOutcome.REJECTED,
    )

    def __init__(
        self,
        *,
        latency: LatencyRecorderInterface = LatencyRecorder(),
        counters: CountersInterface = Counters(),
        spans: SpanFactoryInterface | None = None,
    ) -> None:
        self._latency = latency
        self._counters = counters
        self._spans = spans

    @property
    def spans(self) -> SpanFactoryInterface | None:
        return self._spans

    async def record(self, measurement: Measurement) -> None:
        # Unrecognized kinds, outcomes and metrics are used as their stored text.
        kind, name = str(measurement.subject.kind), measurement.subject.name
        outcome = str(measurement.outcome)
        base = f"vibey.measure.{kind}.{name}"
        failed = measurement.outcome in self.FAILURES
        for reading in measurement.readings:
            if str(reading.metric).endswith("_seconds"):
                self._latency.record(f"{base}.{reading.metric}", reading.value, error=failed)
        self._counters.bump_counter(f"{base}.outcome.{outcome}", 1)
        if self._spans is None:
            return
        span = self._spans.create_span(
            f"vibey.measure.{kind}",
            attributes={
                "vibey.measurement_id": str(measurement.measurement_id),
                "vibey.subject.kind": kind,
                "vibey.subject.name": name,
                "vibey.instance": measurement.instance,
                "vibey.outcome": outcome,
                **{f"vibey.reading.{r.metric}": r.value for r in measurement.readings},
            },
        )
        if span is not None:
            span.end()
