# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The OTLP exporter: the in-process spans and metrics, re-emitted through the OpenTelemetry SDK.

Why this is here and not in `vibey_bootstrap` (CLAUDE.md, "Dogfood the family"):
`vibey.infrastructure.bootstrap.services.telemetry_manager.TelemetryManager` configures Azure Monitor / Application
Insights only, through `configure_azure_monitor` and one connection string. It has no
vendor-neutral OTLP path (no endpoint, protocol or header choice), and it installs the
process-global tracer provider, which is the wrong ownership for a recorder that must
coexist with it. That is a capability gap, and the gap is this module: it uses the SDK's
own providers and readers directly, builds them privately (`TracerProvider.get_tracer`,
never `trace.set_tracer_provider`), and leaves the Azure path exactly as it was.

Nothing here decides what is recorded. `TelemetryTracer` and `TelemetryMetrics` keep their
in-process record and hand every event to this exporter as well; the exporter only
translates (ADR-0016: declared in `interfaces/otel_interface.py`).
"""

from __future__ import annotations

import threading
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from opentelemetry import trace
from opentelemetry.metrics import CallbackOptions, Observation
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import MetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider
from opentelemetry.trace import Span as OtelSpan
from opentelemetry.trace import Status, StatusCode

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.services.interfaces.otlp_telemetry_exporter_interface import (
    OtlpTelemetryExporterInterface,
)
from vibey.infrastructure.engine.services.interfaces.telemetry_exporter_interface import (
    TelemetryExporterInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.span import Span


class OtlpTelemetryExporter(OtlpTelemetryExporterInterface, TelemetryExporterInterface):
    """Re-emits vibey's recorded spans and metrics through an SDK span processor and
    metric reader. Both are injected: production gives it a batching processor and a
    periodic reader over OTLP exporters (`OtlpExporterFactory`), tests give it the SDK's
    in-memory ones, so the translation is exercised without a collector or a socket."""

    _SCOPE = "vibey"

    _NS_PER_SECOND = 1_000_000_000

    _Primitive = str | bool | int | float

    @staticmethod
    def _name(value: Phase | EngineId | str) -> str:
        return value.value if isinstance(value, Phase | EngineId) else str(value)

    @staticmethod
    def _nanoseconds(moment: datetime) -> int:
        return int(moment.timestamp() * OtlpTelemetryExporter._NS_PER_SECOND)

    @staticmethod
    def _attribute(value: object) -> OtlpTelemetryExporter._Primitive:
        """The wire carries strings, bools, ints and floats; anything else is sent as text."""
        if isinstance(value, str | bool | int | float):
            return value
        return str(value)

    _NEVER_EXPORTED = frozenset({"error.message"})

    """Free text stays in the process. An exception message can carry a path, a command line or a
secret the engine printed; the exported record names the exception's type and nothing more."""

    @staticmethod
    def _attributes(values: Mapping[str, object]) -> dict[str, OtlpTelemetryExporter._Primitive]:
        return {
            key: OtlpTelemetryExporter._attribute(value)
            for key, value in values.items()
            if key not in OtlpTelemetryExporter._NEVER_EXPORTED
        }

    def __init__(
        self,
        *,
        span_processor: SpanProcessor,
        metric_reader: MetricReader,
        service_name: str,
    ) -> None:
        resource = Resource.create({"service.name": service_name})
        self._tracer_provider = TracerProvider(resource=resource)
        self._tracer_provider.add_span_processor(span_processor)
        self._tracer = self._tracer_provider.get_tracer(OtlpTelemetryExporter._SCOPE)
        self._meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
        meter = self._meter_provider.get_meter(OtlpTelemetryExporter._SCOPE)

        # Spans are opened when vibey opens them and closed when vibey closes them, so a
        # child can name its parent: the live SDK spans, by vibey span id. Workers run
        # jobs concurrently, hence the lock.
        self._live: dict[str, OtelSpan] = {}
        self._lock = threading.Lock()
        self._depth: dict[tuple[str, str], int] = {}
        self._stopped = False

        self._selections = meter.create_counter(
            "vibey.engine.selections", unit="{selection}", description="Engine selections"
        )
        self._queue_latency = meter.create_histogram(
            "vibey.queue.latency", unit="s", description="Time a job waited in the queue"
        )
        self._phase_duration = meter.create_histogram(
            "vibey.phase.duration", unit="s", description="Time a phase took"
        )
        self._gate_failures = meter.create_counter(
            "vibey.handoff.gate_failures",
            unit="{failure}",
            description="Handoff no-loss gate failures, by rule",
        )
        self._cost = meter.create_counter(
            "vibey.cost.spend", unit="USD", description="Spend, by engine and phase"
        )
        self._jobs = meter.create_counter(
            "vibey.queue.jobs", unit="{job}", description="Job state transitions"
        )
        self._reaped = meter.create_counter(
            "vibey.queue.leases_reaped", unit="{lease}", description="Expired leases reclaimed"
        )
        meter.create_observable_gauge(
            "vibey.queue.depth",
            callbacks=[self._observe_depth],
            unit="{job}",
            description="Jobs by state, as last read",
        )
        self._gates = meter.create_counter(
            "vibey.gates", unit="{gate}", description="Human gates raised and answered"
        )
        self._appends = meter.create_counter(
            "vibey.ledger.appends", unit="{event}", description="Ledger events appended"
        )
        self._append_duration = meter.create_histogram(
            "vibey.ledger.append.duration", unit="s", description="Time a ledger append took"
        )

    # -- spans -------------------------------------------------------------------------

    def span_started(self, span: Span) -> None:
        with self._lock:
            parent = self._live.get(span.parent_id) if span.parent_id is not None else None
        context = trace.set_span_in_context(parent) if parent is not None else None
        live = self._tracer.start_span(
            span.name,
            context=context,
            attributes=OtlpTelemetryExporter._attributes(span.attributes),
            start_time=OtlpTelemetryExporter._nanoseconds(span.start_time),
        )
        with self._lock:
            self._live[span.span_id] = live

    def span_ended(self, span: Span) -> None:
        with self._lock:
            live = self._live.pop(span.span_id, None)
        if live is None:
            return
        # What was set after the span opened (an error, a late attribute) is only known now.
        live.set_attributes(OtlpTelemetryExporter._attributes(span.attributes))
        for event in span.events:
            raw = event["attributes"]
            live.add_event(
                str(event["name"]),
                OtlpTelemetryExporter._attributes(raw) if isinstance(raw, Mapping) else None,
                timestamp=OtlpTelemetryExporter._nanoseconds(
                    datetime.fromisoformat(str(event["timestamp"]))
                ),
            )
        if span.status == "ERROR":
            live.set_status(Status(StatusCode.ERROR, str(span.attributes.get("error.type"))))
        end = span.end_time
        live.end(end_time=OtlpTelemetryExporter._nanoseconds(end) if end is not None else None)

    # -- metrics -----------------------------------------------------------------------

    def record_engine_selection(self, project_id: UUID, engine_id: EngineId | str) -> None:
        self._selections.add(
            1, {"project_id": str(project_id), "engine_id": OtlpTelemetryExporter._name(engine_id)}
        )

    def record_queue_latency(
        self, project_id: UUID, phase: Phase | str, job_kind: str, latency_seconds: float
    ) -> None:
        self._queue_latency.record(
            latency_seconds,
            {
                "project_id": str(project_id),
                "phase": OtlpTelemetryExporter._name(phase),
                "job_kind": job_kind,
            },
        )

    def record_phase_duration(
        self, project_id: UUID, cycle: int, phase: Phase | str, duration_seconds: float
    ) -> None:
        # `cycle` is deliberately not an attribute: it grows without bound, and a metric
        # series per cycle is the cardinality mistake. It is on the job span instead.
        self._phase_duration.record(
            duration_seconds,
            {"project_id": str(project_id), "phase": OtlpTelemetryExporter._name(phase)},
        )

    def record_handoff_gate_failure(self, project_id: UUID, rule_id: str) -> None:
        self._gate_failures.add(1, {"project_id": str(project_id), "rule_id": rule_id})

    def record_cost_spend(
        self,
        project_id: UUID,
        cycle: int,
        phase: Phase | str,
        engine_id: EngineId | str,
        cost_usd: float,
    ) -> None:
        self._cost.add(
            cost_usd,
            {
                "project_id": str(project_id),
                "engine_id": OtlpTelemetryExporter._name(engine_id),
                "phase": OtlpTelemetryExporter._name(phase),
            },
        )

    def record_job_transition(self, project_id: UUID, transition: str) -> None:
        self._jobs.add(1, {"project_id": str(project_id), "transition": transition})

    def record_leases_reaped(self, count: int) -> None:
        if count > 0:
            self._reaped.add(count)

    def record_queue_depth(self, project_id: UUID, depth_by_state: Mapping[str, int]) -> None:
        with self._lock:
            for state, depth in depth_by_state.items():
                self._depth[(str(project_id), state)] = depth

    def record_gate(self, project_id: UUID, kind: str, outcome: str) -> None:
        self._gates.add(1, {"project_id": str(project_id), "kind": kind, "outcome": outcome})

    def record_ledger_append(self, project_id: UUID, kind: str, duration_seconds: float) -> None:
        attributes = {"project_id": str(project_id), "kind": kind}
        self._appends.add(1, attributes)
        self._append_duration.record(duration_seconds, attributes)

    def _observe_depth(self, options: CallbackOptions) -> Iterable[Observation]:
        with self._lock:
            readings = dict(self._depth)
        return [
            Observation(depth, {"project_id": project_id, "state": state})
            for (project_id, state), depth in readings.items()
        ]

    # -- lifecycle ---------------------------------------------------------------------

    def force_flush(self) -> bool:
        spans = self._tracer_provider.force_flush()
        metrics = self._meter_provider.force_flush()
        return bool(spans and metrics)

    def shutdown(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        # Metrics first: its final collection may still read the queue-depth callback.
        self._meter_provider.shutdown()
        self._tracer_provider.shutdown()
