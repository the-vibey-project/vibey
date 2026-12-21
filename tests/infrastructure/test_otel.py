# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.services.otel import Otel
from vibey.infrastructure.engine.services.telemetry_metrics import TelemetryMetrics
from vibey.infrastructure.engine.services.telemetry_tracer import TelemetryTracer


def test_span_recording_and_attributes() -> None:
    tracer = TelemetryTracer()
    project_id = uuid4()

    with tracer.trace_job(
        project_id=project_id,
        cycle=1,
        phase=Phase.BUILD,
        job_kind="build.implement",
        engine_id=EngineId.CLAUDELOOP,
        effort=Effort.LOW,
    ) as span:
        assert span.attributes["project_id"] == str(project_id)
        assert span.attributes["phase"] == "build"
        assert span.attributes["cycle"] == 1
        assert span.attributes["job_kind"] == "build.implement"
        assert span.attributes["engine_id"] == "claudeloop"
        assert span.attributes["effort"] == "low"

        with tracer.trace_turn(engine_id=EngineId.CLAUDELOOP, turn_number=1) as child:
            assert child.parent_id == span.span_id
            assert child.attributes["turn_number"] == 1

    spans = tracer.get_finished_spans()
    assert len(spans) == 2
    assert spans[0].name == "turn"
    assert spans[1].name == "job:build.implement"
    assert spans[1].duration >= timedelta(0)


def test_telemetry_metrics_recording() -> None:
    metrics = TelemetryMetrics()
    project_id = uuid4()

    # Record rotation selections
    metrics.record_engine_selection(project_id, EngineId.CLAUDELOOP)
    metrics.record_engine_selection(project_id, EngineId.CLAUDELOOP)
    metrics.record_engine_selection(project_id, EngineId.CODEXLOOP)

    # Record queue latency and phase duration
    metrics.record_queue_latency(project_id, Phase.BUILD, "build.implement", 0.45)
    metrics.record_phase_duration(project_id, 1, Phase.BUILD, 120.0)

    # Record handoff failure and cost
    metrics.record_handoff_gate_failure(project_id, "R2")
    metrics.record_cost_spend(project_id, 1, Phase.BUILD, EngineId.CLAUDELOOP, 0.75)

    exported = metrics.export_metrics(project_id)
    assert exported["engine_selections"]["claudeloop"] == 2
    assert exported["engine_selections"]["codexloop"] == 1
    assert exported["queue_latencies"]["build.implement"] == [0.45]
    assert exported["phase_durations"]["build"] == [120.0]
    assert exported["handoff_gate_failures"]["R2"] == 1
    assert exported["cost_spend"]["claudeloop"] == 0.75


def test_rotation_fairness_calculation() -> None:
    # Equal weights and equal distribution -> perfect fairness (1.0)
    selections = {"claudeloop": 10, "codexloop": 10}
    weights = {"claudeloop": 1, "codexloop": 1}
    fairness = Otel.calculate_rotation_fairness(selections, weights)
    assert pytest.approx(fairness, 0.01) == 1.0

    # Skewed selections -> lower fairness
    skewed = {"claudeloop": 18, "codexloop": 2}
    skewed_fairness = Otel.calculate_rotation_fairness(skewed, weights)
    assert skewed_fairness < 0.7

    # Empty selections -> 1.0
    assert Otel.calculate_rotation_fairness({}, {}) == 1.0
    assert Otel.calculate_rotation_fairness({"a": 0, "b": 0}, {"a": 1, "b": 1}) == 1.0


def test_trace_handoff_and_error_span() -> None:
    tracer = TelemetryTracer()

    with tracer.trace_handoff(
        from_engine=EngineId.CLAUDELOOP,
        to_engine=EngineId.CODEXLOOP,
        reason="capacity_exhausted",
    ) as span:
        span.set_attribute("custom_k", "custom_v")
        span.add_event("brief_generated", {"mode": "strict"})
        assert span.attributes["from_engine"] == "claudeloop"
        assert span.attributes["to_engine"] == "codexloop"
        assert len(span.events) == 1

    spans = tracer.get_finished_spans()
    assert len(spans) == 1
    assert spans[0].status == "OK"

    # Test error handling
    with pytest.raises(ValueError, match="boom"), tracer.start_span("failing_span"):
        raise ValueError("boom")

    err_spans = tracer.get_finished_spans()
    assert len(err_spans) == 2
    assert err_spans[1].status == "ERROR"
    assert err_spans[1].attributes["error.type"] == "ValueError"

    tracer.clear()
    assert len(tracer.get_finished_spans()) == 0


async def test_overlapping_tasks_keep_their_span_parent_chains() -> None:
    tracer = TelemetryTracer()
    both_started = asyncio.Event()
    started = 0

    async def trace_job(name: str) -> tuple[str, str]:
        nonlocal started
        with tracer.start_span(name) as parent:
            started += 1
            if started == 2:
                both_started.set()
            await both_started.wait()
            with tracer.start_span(f"{name}.child") as child:
                await asyncio.sleep(0)
                return parent.span_id, child.parent_id or ""

    results = await asyncio.gather(trace_job("one"), trace_job("two"))

    assert all(parent_id == child_parent_id for parent_id, child_parent_id in results)
    assert {span.name for span in tracer.get_finished_spans()} == {
        "one",
        "one.child",
        "two",
        "two.child",
    }


def test_span_duration_on_open_span() -> None:
    tracer = TelemetryTracer()
    with tracer.start_span("open") as span:
        dur = span.duration
        assert dur >= timedelta(0)
        assert span.end_time is None


def test_trace_job_with_none_engine_and_effort() -> None:
    tracer = TelemetryTracer()
    with tracer.trace_job(
        project_id=uuid4(),
        cycle=1,
        phase=Phase.BUILD,
        job_kind="build.plan",
        engine_id=None,
        effort=None,
    ) as span:
        assert "engine_id" not in span.attributes
        assert "effort" not in span.attributes


def test_trace_job_with_string_engine_and_effort() -> None:
    tracer = TelemetryTracer()
    with tracer.trace_job(
        project_id=uuid4(),
        cycle=1,
        phase=Phase.BUILD,
        job_kind="build.plan",
        engine_id="custom-engine",
        effort="HIGH",
    ) as span:
        assert span.attributes["engine_id"] == "custom-engine"
        assert span.attributes["effort"] == "high"


def test_trace_turn_with_none_engine_and_turn_number() -> None:
    tracer = TelemetryTracer()
    with tracer.trace_turn(engine_id=None, turn_number=None) as span:
        assert "engine_id" not in span.attributes
        assert "turn_number" not in span.attributes


def test_trace_turn_with_string_engine() -> None:
    tracer = TelemetryTracer()
    with tracer.trace_turn(engine_id="str-engine", turn_number=3) as span:
        assert span.attributes["engine_id"] == "str-engine"


def test_trace_handoff_with_none_engines() -> None:
    tracer = TelemetryTracer()
    with tracer.trace_handoff(from_engine=None, to_engine=None, reason="test") as span:
        assert "from_engine" not in span.attributes
        assert "to_engine" not in span.attributes
        assert span.attributes["reason"] == "test"


def test_trace_handoff_with_string_engines() -> None:
    tracer = TelemetryTracer()
    with tracer.trace_handoff(from_engine="e1", to_engine="e2") as span:
        assert span.attributes["from_engine"] == "e1"
        assert span.attributes["to_engine"] == "e2"


def test_rotation_fairness_with_zero_weight() -> None:
    result = Otel.calculate_rotation_fairness({"a": 5}, {"a": 0})
    assert result == pytest.approx(1.0)


def test_rotation_fairness_with_negative_weight() -> None:
    result = Otel.calculate_rotation_fairness({"a": 5}, {"a": -1})
    assert result == pytest.approx(1.0)


def test_tracer_keeps_only_the_newest_spans() -> None:
    tracer = TelemetryTracer(max_spans=3)
    for index in range(10):
        with tracer.start_span(f"s{index}"):
            pass

    assert [s.name for s in tracer.get_finished_spans()] == ["s7", "s8", "s9"]


def test_tracer_default_cap_is_ten_thousand() -> None:
    tracer = TelemetryTracer()
    for index in range(10_005):
        with tracer.start_span(f"s{index}"):
            pass

    spans = tracer.get_finished_spans()
    assert len(spans) == 10_000
    assert spans[-1].name == "s10004"
    assert spans[0].name == "s5"


def test_metrics_keep_only_the_newest_samples() -> None:
    metrics = TelemetryMetrics(max_samples=2)
    project_id = uuid4()
    for value in (1.0, 2.0, 3.0):
        metrics.record_queue_latency(project_id, Phase.BUILD, "build", value)
        metrics.record_phase_duration(project_id, 1, Phase.BUILD, value)

    exported = metrics.export_metrics(project_id)
    assert exported["queue_latencies"] == {"build": [2.0, 3.0]}
    assert exported["phase_durations"] == {"build": [2.0, 3.0]}
    assert type(exported["queue_latencies"]["build"]) is list  # type: ignore[index]


def test_metrics_default_cap_is_one_thousand() -> None:
    metrics = TelemetryMetrics()
    project_id = uuid4()
    for value in range(1_005):
        metrics.record_queue_latency(project_id, Phase.BUILD, "build", float(value))

    latencies = metrics.export_metrics(project_id)["queue_latencies"]["build"]  # type: ignore[index]
    assert len(latencies) == 1_000
    assert latencies[-1] == 1_004.0


def test_metrics_counters_are_unaffected_by_the_cap() -> None:
    metrics = TelemetryMetrics(max_samples=1)
    project_id = uuid4()
    for _ in range(5):
        metrics.record_engine_selection(project_id, EngineId.CLAUDELOOP)
        metrics.record_handoff_gate_failure(project_id, "rule-1")
        metrics.record_cost_spend(project_id, 1, Phase.BUILD, EngineId.CLAUDELOOP, 0.5)

    exported = metrics.export_metrics(project_id)
    assert exported["engine_selections"] == {"claudeloop": 5}
    assert exported["handoff_gate_failures"] == {"rule-1": 5}
    assert exported["cost_spend"] == {"claudeloop": 2.5}
