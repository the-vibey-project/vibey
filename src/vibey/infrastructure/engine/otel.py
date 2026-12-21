# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""OpenTelemetry tracing and metrics instrumentation (Milestone 8 task 8.3)."""

import logging
from collections import defaultdict, deque
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from vibey.domain.engine.config import DEFAULT_TELEMETRY_MAX_SAMPLES, DEFAULT_TELEMETRY_MAX_SPANS
from vibey.domain.engine.effort import Effort
from vibey.domain.engine.engine import EngineId
from vibey.domain.engine.phase import Phase
from vibey.infrastructure.engine.interfaces.otel_interface import (
    ExporterRelayInterface,
    TelemetryExporterInterface,
    TelemetryMetricsInterface,
    TelemetryTracerInterface,
)

_LOG = logging.getLogger(__name__)


class ExporterRelay(ExporterRelayInterface):
    """Calls one hook on the optional exporter, and never lets it fail the caller.

    Telemetry is a side channel: a collector that is down, slow or misconfigured must
    cost a job nothing. A failure is logged -- once per hook, so an outage that fails
    every span says so once rather than flooding the log -- and swallowed. With no
    exporter (the default) every call is a no-op.
    """

    def __init__(self, exporter: TelemetryExporterInterface | None) -> None:
        self._exporter = exporter
        self._warned: set[str] = set()

    def call(self, hook: str, *args: object) -> None:
        if self._exporter is None:
            return
        try:
            getattr(self._exporter, hook)(*args)
        except Exception as exc:  # nothing here may raise: that is the point of the relay
            if hook not in self._warned:
                self._warned.add(hook)
                _LOG.warning(
                    "OpenTelemetry export failed in %s (%s: %s); further %s failures are "
                    "not logged",
                    hook,
                    type(exc).__name__,
                    exc,
                    hook,
                )


@dataclass(slots=True)
class Span:
    span_id: str
    name: str
    parent_id: str | None = None
    start_time: datetime = field(default_factory=lambda: datetime.now(UTC))
    end_time: datetime | None = None
    attributes: dict[str, object] = field(default_factory=dict)
    events: list[dict[str, object]] = field(default_factory=list)
    status: str = "OK"

    @property
    def duration(self) -> timedelta:
        if self.end_time is None:
            return datetime.now(UTC) - self.start_time
        return self.end_time - self.start_time

    def set_attribute(self, key: str, value: object) -> None:
        self.attributes[key] = value

    def add_event(self, name: str, attributes: dict[str, object] | None = None) -> None:
        self.events.append(
            {
                "name": name,
                "timestamp": datetime.now(UTC).isoformat(),
                "attributes": attributes or {},
            }
        )

    def finish(self, status: str = "OK") -> None:
        self.status = status
        self.end_time = datetime.now(UTC)


class TelemetryTracer(TelemetryTracerInterface):
    def __init__(
        self,
        max_spans: int = DEFAULT_TELEMETRY_MAX_SPANS,
        *,
        exporter: TelemetryExporterInterface | None = None,
    ) -> None:
        # The OTLP exporter, when `[telemetry.otlp]` is on (bootstrap.py is the only caller
        # that passes one). Every span is also sent to it as it starts and as it ends.
        self._relay = ExporterRelay(exporter)
        # Newest `max_spans` finished spans: a deque drops from the left, so the most
        # recent span is never the one discarded. Declared as `[telemetry] max_spans`.
        self._spans: deque[Span] = deque(maxlen=max_spans)
        # One tracer is shared by every worker task.  The active parent chain
        # belongs to the current asyncio context, not to the process: a global
        # list lets overlapping jobs adopt one another's spans and pop the
        # wrong parent when they finish out of order.
        self._active_stack: ContextVar[tuple[Span, ...]] = ContextVar(
            "telemetry_active_stack", default=()
        )

    @contextmanager
    def start_span(
        self,
        name: str,
        *,
        parent_id: str | None = None,
        attributes: dict[str, object] | None = None,
    ) -> Iterator[Span]:
        stack = self._active_stack.get()
        current_parent = parent_id or (stack[-1].span_id if stack else None)
        span = Span(
            span_id=uuid4().hex[:16],
            name=name,
            parent_id=current_parent,
            attributes=dict(attributes or {}),
        )
        token = self._active_stack.set((*stack, span))
        self._relay.call("span_started", span)
        try:
            yield span
            span.finish("OK")
        except Exception as exc:
            span.finish("ERROR")
            span.set_attribute("error.type", type(exc).__name__)
            span.set_attribute("error.message", str(exc))
            raise
        finally:
            self._active_stack.reset(token)
            self._spans.append(span)
            self._relay.call("span_ended", span)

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
    ) -> Iterator[Span]:
        attrs: dict[str, object] = {
            "project_id": str(project_id),
            "cycle": cycle,
            "phase": phase.value if isinstance(phase, Phase) else str(phase),
            "job_kind": job_kind,
        }
        if engine_id is not None:
            attrs["engine_id"] = (
                engine_id.value if isinstance(engine_id, EngineId) else str(engine_id)
            )
        if effort is not None:
            attrs["effort"] = (
                effort.name.lower() if isinstance(effort, Effort) else str(effort).lower()
            )

        attrs.update(extra_attributes)
        with self.start_span(f"job:{job_kind}", attributes=attrs) as span:
            yield span

    @contextmanager
    def trace_turn(
        self,
        *,
        engine_id: EngineId | str | None = None,
        turn_number: int | None = None,
        **extra_attributes: object,
    ) -> Iterator[Span]:
        attrs: dict[str, object] = {}
        if engine_id is not None:
            attrs["engine_id"] = (
                engine_id.value if isinstance(engine_id, EngineId) else str(engine_id)
            )
        if turn_number is not None:
            attrs["turn_number"] = turn_number
        attrs.update(extra_attributes)
        with self.start_span("turn", attributes=attrs) as span:
            yield span

    @contextmanager
    def trace_handoff(
        self,
        *,
        from_engine: EngineId | str | None = None,
        to_engine: EngineId | str | None = None,
        **extra_attributes: object,
    ) -> Iterator[Span]:
        attrs: dict[str, object] = {}
        if from_engine is not None:
            attrs["from_engine"] = (
                from_engine.value if isinstance(from_engine, EngineId) else str(from_engine)
            )
        if to_engine is not None:
            attrs["to_engine"] = (
                to_engine.value if isinstance(to_engine, EngineId) else str(to_engine)
            )
        attrs.update(extra_attributes)
        with self.start_span("handoff", attributes=attrs) as span:
            yield span

    def get_finished_spans(self) -> list[Span]:
        return list(self._spans)

    def clear(self) -> None:
        self._spans.clear()
        self._active_stack.set(())


class TelemetryMetrics(TelemetryMetricsInterface):
    def __init__(
        self,
        max_samples: int = DEFAULT_TELEMETRY_MAX_SAMPLES,
        *,
        exporter: TelemetryExporterInterface | None = None,
    ) -> None:
        self._relay = ExporterRelay(exporter)
        # Each latency or duration series keeps its newest `max_samples` values
        # (`[telemetry] max_samples`). The counters below are bounded by distinct keys.
        self._selections: dict[UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._queue_latencies: dict[UUID, dict[str, deque[float]]] = defaultdict(
            lambda: defaultdict(lambda: deque(maxlen=max_samples))
        )
        self._phase_durations: dict[UUID, dict[str, deque[float]]] = defaultdict(
            lambda: defaultdict(lambda: deque(maxlen=max_samples))
        )
        self._handoff_failures: dict[UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._cost_spend: dict[UUID, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        # Queue, gate and ledger counters the repositories report (RepositoryTelemetry):
        # bounded by distinct transition / "kind:outcome" / event-kind keys.
        self._job_transitions: dict[UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._queue_depth: dict[UUID, dict[str, int]] = {}
        self._gates: dict[UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._ledger_appends: dict[UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self.leases_reaped = 0

    def record_engine_selection(self, project_id: UUID, engine_id: EngineId | str) -> None:
        key = engine_id.value if isinstance(engine_id, EngineId) else str(engine_id)
        self._selections[project_id][key] += 1
        self._relay.call("record_engine_selection", project_id, engine_id)

    def record_queue_latency(
        self, project_id: UUID, phase: Phase | str, job_kind: str, latency_seconds: float
    ) -> None:
        self._queue_latencies[project_id][job_kind].append(latency_seconds)
        self._relay.call("record_queue_latency", project_id, phase, job_kind, latency_seconds)

    def record_phase_duration(
        self, project_id: UUID, cycle: int, phase: Phase | str, duration_seconds: float
    ) -> None:
        p_str = phase.value if isinstance(phase, Phase) else str(phase)
        self._phase_durations[project_id][p_str].append(duration_seconds)
        self._relay.call("record_phase_duration", project_id, cycle, phase, duration_seconds)

    def record_handoff_gate_failure(self, project_id: UUID, rule_id: str) -> None:
        self._handoff_failures[project_id][rule_id] += 1
        self._relay.call("record_handoff_gate_failure", project_id, rule_id)

    def record_cost_spend(
        self,
        project_id: UUID,
        cycle: int,
        phase: Phase | str,
        engine_id: EngineId | str,
        cost_usd: float,
    ) -> None:
        eng_str = engine_id.value if isinstance(engine_id, EngineId) else str(engine_id)
        self._cost_spend[project_id][eng_str] += cost_usd
        self._relay.call("record_cost_spend", project_id, cycle, phase, engine_id, cost_usd)

    def record_job_transition(self, project_id: UUID, transition: str) -> None:
        self._job_transitions[project_id][transition] += 1
        self._relay.call("record_job_transition", project_id, transition)

    def record_leases_reaped(self, count: int) -> None:
        self.leases_reaped += count
        self._relay.call("record_leases_reaped", count)

    def record_queue_depth(self, project_id: UUID, depth_by_state: Mapping[str, int]) -> None:
        # The latest reading, not a running total: depth is a level, not a count of events.
        self._queue_depth[project_id] = dict(depth_by_state)
        self._relay.call("record_queue_depth", project_id, depth_by_state)

    def record_gate(self, project_id: UUID, kind: str, outcome: str) -> None:
        self._gates[project_id][f"{kind}:{outcome}"] += 1
        self._relay.call("record_gate", project_id, kind, outcome)

    def record_ledger_append(self, project_id: UUID, kind: str, duration_seconds: float) -> None:
        self._ledger_appends[project_id][kind] += 1
        self._relay.call("record_ledger_append", project_id, kind, duration_seconds)

    def export_metrics(self, project_id: UUID) -> dict[str, object]:
        return {
            "engine_selections": dict(self._selections.get(project_id, {})),
            "queue_latencies": {
                kind: list(values)
                for kind, values in self._queue_latencies.get(project_id, {}).items()
            },
            "phase_durations": {
                phase: list(values)
                for phase, values in self._phase_durations.get(project_id, {}).items()
            },
            "handoff_gate_failures": dict(self._handoff_failures.get(project_id, {})),
            "cost_spend": dict(self._cost_spend.get(project_id, {})),
            "job_transitions": dict(self._job_transitions.get(project_id, {})),
            "queue_depth": dict(self._queue_depth.get(project_id, {})),
            "gates": dict(self._gates.get(project_id, {})),
            "ledger_appends": dict(self._ledger_appends.get(project_id, {})),
        }


def calculate_rotation_fairness(selections: Mapping[str, int], weights: Mapping[str, int]) -> float:
    """Calculates Jain's Fairness Index over weighted selection ratios.

    Returns a score in [0.0, 1.0], where 1.0 is perfectly fair relative
    to declared rotation weights.
    """
    keys = set(selections.keys()) | set(weights.keys())
    if not keys:
        return 1.0

    ratios: list[float] = []
    for k in keys:
        w = float(weights.get(k, 1))
        if w <= 0:
            w = 1.0
        x = float(selections.get(k, 0))
        ratios.append(x / w)

    total_ratio = sum(ratios)
    if total_ratio == 0:
        return 1.0

    sum_sq = sum(r * r for r in ratios)
    n = len(ratios)
    fairness = (total_ratio * total_ratio) / (n * sum_sq)
    return min(max(fairness, 0.0), 1.0)
