# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections import defaultdict, deque
from collections.abc import Mapping
from uuid import UUID

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.exporter_relay import ExporterRelay
from vibey.infrastructure.engine.services.interfaces.telemetry_exporter_interface import (
    TelemetryExporterInterface,
)
from vibey.infrastructure.engine.services.interfaces.telemetry_metrics_interface import (
    TelemetryMetricsInterface,
)


class TelemetryMetrics(TelemetryMetricsInterface):
    def __init__(
        self,
        max_samples: int = Config.DEFAULT_TELEMETRY_MAX_SAMPLES,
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
