# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The movable clock and the observability fakes (#405)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from tests.fakes.observability import (
    InMemoryTelemetryMetrics,
    InMemoryTelemetryTracer,
    LogLine,
    Notification,
    RecordingLogger,
    RecordingNotificationSink,
)
from tests.fakes.system import FakeClock
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase

_T0 = datetime(2026, 1, 1, tzinfo=UTC)


def test_clock_advances_and_refuses_to_go_backwards() -> None:
    clock = FakeClock()

    assert clock.now() == _T0
    assert clock.advance(timedelta(minutes=1)) == _T0 + timedelta(minutes=1) == clock.now()
    clock.set(_T0 + timedelta(hours=1))
    assert clock.now() == _T0 + timedelta(hours=1)
    with pytest.raises(ValueError, match="does not run backwards"):
        clock.advance(timedelta(seconds=-1))
    with pytest.raises(ValueError, match="does not run backwards"):
        clock.set(_T0)


def test_clock_refuses_a_naive_instant() -> None:
    naive = datetime(2026, 1, 1)

    with pytest.raises(ValueError, match="timezone"):
        FakeClock(naive)
    with pytest.raises(ValueError, match="timezone"):
        FakeClock().set(naive)


def test_bound_logger_shares_lines_and_merges_context() -> None:
    logger = RecordingLogger()
    bound = logger.bind(job="j1").bind(phase="build")

    logger.debug("a", n=1)
    bound.info("b")
    bound.warning("c")
    logger.error("d")

    assert bound is not logger
    assert logger.lines == [
        LogLine("debug", "a", {"n": 1}),
        LogLine("info", "b", {}, {"job": "j1", "phase": "build"}),
        LogLine("warning", "c", {}, {"job": "j1", "phase": "build"}),
        LogLine("error", "d", {}),
    ]
    assert logger.events() == ["a", "b", "c", "d"]
    assert logger.events("warning") == ["c"]


async def test_sink_records_every_field_and_can_be_disabled() -> None:
    project = uuid4()
    sink = RecordingNotificationSink()

    answer = await sink.notify(
        project_id=project,
        kind="k",
        title="t",
        message="m",
        payload={"a": 1},
        config={"b": 2},
    )

    assert answer == {"enabled": True, "desktop": False, "webhooks": []}
    assert sink.sent == [Notification(project, "k", "t", "m", {"a": 1}, {"b": 2})]
    off = RecordingNotificationSink(enabled=False)
    assert await off.notify(project_id=project, kind="k", title="t", message="m") == {
        "enabled": False
    }
    assert off.sent == []


def test_tracer_records_attributes_and_the_exception_event() -> None:
    tracer = InMemoryTelemetryTracer()
    project = uuid4()

    with tracer.trace_job(
        project_id=project,
        cycle=1,
        phase=Phase.BUILD,
        job_kind="build.implement",
        engine_id=EngineId.CLAUDELOOP,
        extra="x",
    ) as span:
        span.set_attribute("late", 2)
        span.add_event("seen")
    with pytest.raises(KeyError), tracer.trace_turn(turn_number=3):
        raise KeyError("boom")
    with tracer.trace_handoff(from_engine=EngineId.CLAUDELOOP):
        pass

    job, turn, handoff = tracer.spans
    assert (job.name, turn.name, handoff.name) == ("job", "turn", "handoff")
    assert job.attributes == {
        "project_id": project,
        "cycle": 1,
        "phase": Phase.BUILD.value,
        "job_kind": "build.implement",
        "engine_id": EngineId.CLAUDELOOP.value,
        "effort": None,
        "extra": "x",
        "late": 2,
    }
    assert job.events == [("seen", {})]
    assert turn.events == [("exception", {"type": "KeyError"})]
    assert handoff.attributes["from_engine"] == EngineId.CLAUDELOOP.value


def test_metrics_record_named_arguments() -> None:
    metrics, project = InMemoryTelemetryMetrics(), uuid4()

    metrics.record_engine_selection(project, EngineId.CLAUDELOOP)
    metrics.record_queue_latency(project, Phase.BUILD, "k", 1.5)
    metrics.record_phase_duration(project, 1, Phase.BUILD, 2.0)
    metrics.record_handoff_gate_failure(project, "r1")
    metrics.record_cost_spend(project, 1, Phase.BUILD, EngineId.CLAUDELOOP, 0.25)

    assert [name for name, _ in metrics.records] == [
        "record_engine_selection",
        "record_queue_latency",
        "record_phase_duration",
        "record_handoff_gate_failure",
        "record_cost_spend",
    ]
    assert metrics.values("record_queue_latency") == [
        {"project_id": project, "phase": Phase.BUILD, "job_kind": "k", "latency_seconds": 1.5}
    ]
    assert metrics.values("record_cost_spend")[0]["cost_usd"] == 0.25
    assert metrics.values("record_phase_duration")[0]["duration_seconds"] == 2.0
