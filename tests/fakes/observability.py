# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The observability ports, recording in memory what they were told."""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import UUID

from vibey.domain.engine.models.correlation_id import CorrelationId
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase


@dataclass(frozen=True)
class LogLine:
    level: str
    event: str
    fields: dict[str, Any]
    bound: dict[str, Any] = field(default_factory=dict)


class RecordingLogger:
    """Implements `LoggerInterface`. A bound logger writes to the same `lines`."""

    def __init__(
        self, lines: list[LogLine] | None = None, bound: Mapping[str, Any] | None = None
    ) -> None:
        self.lines: list[LogLine] = lines if lines is not None else []
        self._bound = dict(bound or {})

    def bind(self, **kwargs: Any) -> "RecordingLogger":
        return RecordingLogger(self.lines, {**self._bound, **kwargs})

    def debug(self, event: str, **kwargs: Any) -> None:
        self._write("debug", event, kwargs)

    def info(self, event: str, **kwargs: Any) -> None:
        self._write("info", event, kwargs)

    def warning(self, event: str, **kwargs: Any) -> None:
        self._write("warning", event, kwargs)

    def error(self, event: str, **kwargs: Any) -> None:
        self._write("error", event, kwargs)

    def events(self, level: str | None = None) -> list[str]:
        return [line.event for line in self.lines if level in (None, line.level)]

    def _write(self, level: str, event: str, fields: Mapping[str, Any]) -> None:
        self.lines.append(LogLine(level, event, dict(fields), dict(self._bound)))


@dataclass(frozen=True)
class Notification:
    project_id: UUID
    kind: str
    title: str
    message: str
    payload: Mapping[str, object] | None
    config: Mapping[str, object] | None


class RecordingNotificationSink:
    """Implements `NotificationSinkInterface`. Disabled, it delivers and records nothing."""

    def __init__(self, *, enabled: bool = True) -> None:
        self._enabled = enabled
        self.sent: list[Notification] = []

    async def notify(
        self,
        *,
        project_id: UUID,
        kind: str,
        title: str,
        message: str,
        payload: Mapping[str, object] | None = None,
        config: Mapping[str, object] | None = None,
    ) -> Mapping[str, object]:
        if not self._enabled:
            return {"enabled": False}
        self.sent.append(Notification(project_id, kind, title, message, payload, config))
        return {"enabled": True, "desktop": False, "webhooks": []}


class RecordedSpan:
    """Implements `TelemetrySpanInterface`."""

    def __init__(self, name: str, attributes: Mapping[str, object] | None = None) -> None:
        self.name = name
        self.attributes: dict[str, object] = dict(attributes or {})
        self.events: list[tuple[str, dict[str, object]]] = []

    def set_attribute(self, key: str, value: object) -> None:
        self.attributes[key] = value

    def add_event(self, name: str, attributes: dict[str, object] | None = None) -> None:
        self.events.append((name, dict(attributes or {})))


class InMemoryTelemetryTracer:
    """Implements `TelemetryTracerInterface`. `spans` holds every span opened, in order."""

    def __init__(self) -> None:
        self.spans: list[RecordedSpan] = []

    @contextmanager
    def trace_job(
        self,
        *,
        project_id: UUID,
        cycle: int,
        phase: Phase | str,
        job_kind: str,
        engine_id: EngineId | str | None = None,
        effort: Effort | str | None = None,
        **extra_attributes: object,
    ) -> Iterator[RecordedSpan]:
        attributes = {
            "project_id": project_id,
            "cycle": cycle,
            "phase": phase,
            "job_kind": job_kind,
            "engine_id": engine_id,
            "effort": effort,
            **extra_attributes,
        }
        with self._span("job", attributes) as span:
            yield span

    @contextmanager
    def trace_turn(
        self,
        *,
        engine_id: EngineId | str | None = None,
        turn_number: int | None = None,
        **extra_attributes: object,
    ) -> Iterator[RecordedSpan]:
        attributes = {"engine_id": engine_id, "turn_number": turn_number, **extra_attributes}
        with self._span("turn", attributes) as span:
            yield span

    @contextmanager
    def trace_handoff(
        self,
        *,
        from_engine: EngineId | str | None = None,
        to_engine: EngineId | str | None = None,
        **extra_attributes: object,
    ) -> Iterator[RecordedSpan]:
        attributes = {"from_engine": from_engine, "to_engine": to_engine, **extra_attributes}
        with self._span("handoff", attributes) as span:
            yield span

    @contextmanager
    def _span(self, name: str, attributes: Mapping[str, object]) -> Iterator[RecordedSpan]:
        span = RecordedSpan(
            name, {k: v.value if isinstance(v, Enum) else v for k, v in attributes.items()}
        )
        self.spans.append(span)
        try:
            yield span
        except BaseException as exc:
            span.add_event("exception", {"type": type(exc).__name__})
            raise


class InMemoryTelemetryMetrics:
    """Implements `TelemetryMetricsInterface`. `records` is (method, arguments by name)."""

    def __init__(self) -> None:
        self.records: list[tuple[str, dict[str, object]]] = []

    def record_engine_selection(self, project_id: UUID, engine_id: EngineId | str) -> None:
        self._record("record_engine_selection", project_id=project_id, engine_id=engine_id)

    def record_queue_latency(
        self, project_id: UUID, phase: Phase | str, job_kind: str, latency_seconds: float
    ) -> None:
        self._record(
            "record_queue_latency",
            project_id=project_id,
            phase=phase,
            job_kind=job_kind,
            latency_seconds=latency_seconds,
        )

    def record_phase_duration(
        self, project_id: UUID, cycle: int, phase: Phase | str, duration_seconds: float
    ) -> None:
        self._record(
            "record_phase_duration",
            project_id=project_id,
            cycle=cycle,
            phase=phase,
            duration_seconds=duration_seconds,
        )

    def record_handoff_gate_failure(self, project_id: UUID, rule_id: str) -> None:
        self._record("record_handoff_gate_failure", project_id=project_id, rule_id=rule_id)

    def record_cost_spend(
        self,
        project_id: UUID,
        cycle: int,
        phase: Phase | str,
        engine_id: EngineId | str,
        cost_usd: float,
    ) -> None:
        self._record(
            "record_cost_spend",
            project_id=project_id,
            cycle=cycle,
            phase=phase,
            engine_id=engine_id,
            cost_usd=cost_usd,
        )

    def values(self, name: str) -> list[dict[str, object]]:
        return [arguments for method, arguments in self.records if method == name]

    def _record(self, method: str, **arguments: object) -> None:
        self.records.append((method, arguments))


class RecordingLogScope:
    """Implements `LogCorrelationScopeInterface`: the ids it was given, and whether one
    is bound now."""

    def __init__(self) -> None:
        self.bound_ids: list[str] = []
        self.active = False

    @contextmanager
    def bound(self, correlation_id: CorrelationId) -> Iterator[str]:
        self.bound_ids.append(str(correlation_id.value))
        self.active = True
        try:
            yield str(correlation_id.value)
        finally:
            self.active = False
