# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The OTLP bridge: in-process spans and metrics, re-emitted through the OpenTelemetry SDK.

Hermetic by construction: the SDK's in-memory exporter and metric reader stand in for a
collector, so nothing here opens a socket."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from uuid import uuid4

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.services.otlp_telemetry_exporter import OtlpTelemetryExporter
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics
from vibey.infrastructure.engine.services.telemetry_tracer import TelemetryTracer


@dataclass
class Rig:
    exporter: OtlpTelemetryExporter
    spans: InMemorySpanExporter
    reader: InMemoryMetricReader

    def finished(self) -> list[ReadableSpan]:
        return list(self.spans.get_finished_spans())

    def points(self, name: str) -> list[tuple[dict[str, object], object]]:
        """(attributes, value-or-sum) of every data point of metric `name`."""
        data = self.reader.get_metrics_data()
        found: list[tuple[dict[str, object], object]] = []
        for resource in data.resource_metrics if data else ():
            for scope in resource.scope_metrics:
                for metric in scope.metrics:
                    if metric.name != name:
                        continue
                    for point in metric.data.data_points:
                        value = getattr(point, "value", None)
                        if value is None:
                            value = point.sum
                        found.append((dict(point.attributes or {}), value))
        return found


@pytest.fixture
def rig() -> Iterator[Rig]:
    spans = InMemorySpanExporter()
    reader = InMemoryMetricReader()
    exporter = OtlpTelemetryExporter(
        span_processor=SimpleSpanProcessor(spans),
        metric_reader=reader,
        service_name="vibey-test",
    )
    yield Rig(exporter, spans, reader)
    exporter.shutdown()


def test_a_job_and_its_turn_leave_as_a_parent_and_child_span(rig: Rig) -> None:
    tracer = TelemetryTracer(exporter=rig.exporter)
    project_id = uuid4()

    with (
        tracer.trace_job(
            project_id=project_id,
            cycle=2,
            phase=Phase.BUILD,
            job_kind="build.implement",
            engine_id=EngineId.CLAUDELOOP,
            effort=Effort.LOW,
        ),
        tracer.trace_turn(engine_id=EngineId.CLAUDELOOP, turn_number=1),
    ):
        pass

    turn, job = rig.finished()
    assert (turn.name, job.name) == ("turn", "job:build.implement")
    assert turn.parent is not None
    assert turn.parent.span_id == job.context.span_id
    assert turn.context.trace_id == job.context.trace_id
    assert job.parent is None
    assert dict(job.attributes or {}) == {
        "project_id": str(project_id),
        "cycle": 2,
        "phase": "build",
        "job_kind": "build.implement",
        "engine_id": "claudeloop",
        "effort": "low",
    }
    assert job.status.status_code is StatusCode.OK or job.status.status_code is StatusCode.UNSET
    assert job.resource.attributes["service.name"] == "vibey-test"
    assert job.start_time is not None and job.end_time is not None
    assert job.end_time >= job.start_time


def test_the_exported_span_keeps_the_in_process_clock(rig: Rig) -> None:
    tracer = TelemetryTracer(exporter=rig.exporter)
    with tracer.start_span("timed"):
        pass
    (exported,) = rig.finished()
    (kept,) = tracer.get_finished_spans()
    assert exported.start_time == int(kept.start_time.timestamp() * 1_000_000_000)
    assert exported.end_time == int(kept.end_time.timestamp() * 1_000_000_000)  # type: ignore[union-attr]


def test_a_failing_span_is_exported_with_an_error_status(rig: Rig) -> None:
    tracer = TelemetryTracer(exporter=rig.exporter)
    with pytest.raises(RuntimeError), tracer.start_span("boom"):
        raise RuntimeError("no engine")

    (exported,) = rig.finished()
    assert exported.status.status_code is StatusCode.ERROR
    assert exported.attributes is not None
    assert exported.attributes["error.type"] == "RuntimeError"
    # The exception's text stays in the process: it can hold a path or a secret.
    assert "error.message" not in exported.attributes
    assert exported.status.description == "RuntimeError"


def test_events_and_late_attributes_reach_the_exported_span(rig: Rig) -> None:
    tracer = TelemetryTracer(exporter=rig.exporter)
    with tracer.start_span("handoff") as span:
        span.set_attribute("late", True)
        span.add_event("brief", {"lines": 3})
        span.add_event("bare")

    (exported,) = rig.finished()
    assert exported.attributes is not None and exported.attributes["late"] is True
    assert [e.name for e in exported.events] == ["brief", "bare"]
    assert dict(exported.events[0].attributes or {}) == {"lines": 3}


def test_an_attribute_the_wire_cannot_carry_is_sent_as_text(rig: Rig) -> None:
    tracer = TelemetryTracer(exporter=rig.exporter)
    marker = object()
    with tracer.start_span(
        "odd", attributes={"obj": marker, "none": None, "ratio": 0.5, "n": 3, "ok": False}
    ):
        pass

    (exported,) = rig.finished()
    attributes = dict(exported.attributes or {})
    assert attributes["obj"] == str(marker)
    assert attributes["none"] == "None"
    assert attributes["ratio"] == 0.5
    assert attributes["n"] == 3
    assert attributes["ok"] is False


def test_a_parent_the_exporter_never_saw_makes_a_root_span(rig: Rig) -> None:
    tracer = TelemetryTracer(exporter=rig.exporter)
    with tracer.start_span("orphan", parent_id="deadbeefdeadbeef"):
        pass
    (exported,) = rig.finished()
    assert exported.parent is None


def test_each_metric_leaves_under_its_declared_name_and_attributes(rig: Rig) -> None:
    metrics = TelemetryMetrics(exporter=rig.exporter)
    project = uuid4()

    metrics.record_engine_selection(project, EngineId.CODEXLOOP)
    metrics.record_queue_latency(project, Phase.BUILD, "build.implement", 0.5)
    metrics.record_phase_duration(project, 1, Phase.REVIEW, 12.0)
    metrics.record_handoff_gate_failure(project, "R3")
    metrics.record_cost_spend(project, 1, Phase.BUILD, EngineId.CLAUDELOOP, 0.25)
    metrics.record_job_transition(project, "claimed")
    metrics.record_leases_reaped(2)
    metrics.record_gate(project, "budget_exhausted", "raised")
    metrics.record_ledger_append(project, "TurnCompleted", 0.01)

    pid = str(project)
    assert rig.points("vibey.engine.selections") == [
        ({"project_id": pid, "engine_id": "codexloop"}, 1)
    ]
    assert rig.points("vibey.queue.latency") == [
        ({"project_id": pid, "phase": "build", "job_kind": "build.implement"}, 0.5)
    ]
    assert rig.points("vibey.phase.duration") == [({"project_id": pid, "phase": "review"}, 12.0)]
    assert rig.points("vibey.handoff.gate_failures") == [({"project_id": pid, "rule_id": "R3"}, 1)]
    assert rig.points("vibey.cost.spend") == [
        ({"project_id": pid, "engine_id": "claudeloop", "phase": "build"}, 0.25)
    ]
    assert rig.points("vibey.queue.jobs") == [({"project_id": pid, "transition": "claimed"}, 1)]
    assert rig.points("vibey.queue.leases_reaped") == [({}, 2)]
    assert rig.points("vibey.gates") == [
        ({"project_id": pid, "kind": "budget_exhausted", "outcome": "raised"}, 1)
    ]
    assert rig.points("vibey.ledger.append.duration") == [
        ({"project_id": pid, "kind": "TurnCompleted"}, 0.01)
    ]
    assert rig.points("vibey.ledger.appends") == [({"project_id": pid, "kind": "TurnCompleted"}, 1)]


def test_a_zero_reap_is_not_a_data_point(rig: Rig) -> None:
    TelemetryMetrics(exporter=rig.exporter).record_leases_reaped(0)
    assert rig.points("vibey.queue.leases_reaped") == []


def test_queue_depth_is_the_latest_reading_per_project_and_state(rig: Rig) -> None:
    metrics = TelemetryMetrics(exporter=rig.exporter)
    one, two = uuid4(), uuid4()
    metrics.record_queue_depth(one, {"ready": 5, "leased": 1})
    metrics.record_queue_depth(one, {"ready": 3, "leased": 2})
    metrics.record_queue_depth(two, {"ready": 9})

    points = sorted((a["project_id"], a["state"], v) for a, v in rig.points("vibey.queue.depth"))
    assert points == sorted(
        [(str(one), "ready", 3), (str(one), "leased", 2), (str(two), "ready", 9)]
    )


def test_shutdown_flushes_and_is_idempotent(rig: Rig) -> None:
    tracer = TelemetryTracer(exporter=rig.exporter)
    with tracer.start_span("last"):
        pass
    rig.exporter.shutdown()
    rig.exporter.shutdown()
    assert [s.name for s in rig.finished()] == ["last"]


def test_force_flush_reports_success(rig: Rig) -> None:
    assert rig.exporter.force_flush() is True


class _Exploding:
    """An exporter whose every hook raises: a collector outage must cost a job nothing."""

    def __getattr__(self, name: str) -> object:
        def hook(*_args: object, **_kwargs: object) -> None:
            raise OSError(f"collector down in {name}")

        return hook


def test_a_broken_exporter_never_breaks_the_tracer_and_is_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tracer = TelemetryTracer(exporter=_Exploding())  # type: ignore[arg-type]
    with caplog.at_level(logging.WARNING, logger="vibey.infrastructure.engine.services.otel"):
        with tracer.start_span("survives"):
            pass
        with tracer.start_span("survives again"):
            pass

    assert [s.name for s in tracer.get_finished_spans()] == ["survives", "survives again"]
    # Said once per hook, not once per span: an outage must not flood the log either.
    messages = [r.getMessage() for r in caplog.records]
    assert sum("span_started" in m for m in messages) == 1
    assert sum("span_ended" in m for m in messages) == 1


def test_a_broken_exporter_never_breaks_the_metrics(caplog: pytest.LogCaptureFixture) -> None:
    metrics = TelemetryMetrics(exporter=_Exploding())  # type: ignore[arg-type]
    project = uuid4()
    with caplog.at_level(logging.WARNING, logger="vibey.infrastructure.engine.services.otel"):
        metrics.record_engine_selection(project, EngineId.CLAUDELOOP)
        metrics.record_engine_selection(project, EngineId.CLAUDELOOP)

    assert metrics.export_metrics(project)["engine_selections"] == {"claudeloop": 2}
    assert sum("record_engine_selection" in r.getMessage() for r in caplog.records) == 1


def test_without_an_exporter_the_new_records_still_land_in_process() -> None:
    metrics = TelemetryMetrics()
    project = uuid4()
    metrics.record_job_transition(project, "claimed")
    metrics.record_job_transition(project, "claimed")
    metrics.record_leases_reaped(3)
    metrics.record_queue_depth(project, {"ready": 4})
    metrics.record_gate(project, "scope", "raised")
    metrics.record_ledger_append(project, "PhaseStarted", 0.2)

    exported = metrics.export_metrics(project)
    assert exported["job_transitions"] == {"claimed": 2}
    assert exported["queue_depth"] == {"ready": 4}
    assert exported["gates"] == {"scope:raised": 1}
    assert exported["ledger_appends"] == {"PhaseStarted": 1}
    assert metrics.leases_reaped == 3


def test_ending_a_span_the_exporter_never_saw_is_a_no_op(rig: Rig) -> None:
    from vibey.infrastructure.engine.services.span import Span

    rig.exporter.span_ended(Span(span_id="neverstarted", name="ghost"))
    assert rig.finished() == []
