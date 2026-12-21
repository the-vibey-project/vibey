# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OtlpTelemetryExporter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.phase import Phase
    from vibey.infrastructure.engine.services.interfaces.span_interface import SpanInterface


@runtime_checkable
class OtlpTelemetryExporterInterface(Protocol):
    def span_started(self, span: SpanInterface) -> None: ...

    def span_ended(self, span: SpanInterface) -> None: ...

    def record_engine_selection(self, project_id: UUID, engine_id: EngineId | str) -> None: ...

    def record_queue_latency(
        self, project_id: UUID, phase: Phase | str, job_kind: str, latency_seconds: float
    ) -> None: ...

    def record_phase_duration(
        self, project_id: UUID, cycle: int, phase: Phase | str, duration_seconds: float
    ) -> None: ...

    def record_handoff_gate_failure(self, project_id: UUID, rule_id: str) -> None: ...

    def record_cost_spend(
        self,
        project_id: UUID,
        cycle: int,
        phase: Phase | str,
        engine_id: EngineId | str,
        cost_usd: float,
    ) -> None: ...

    def record_job_transition(self, project_id: UUID, transition: str) -> None: ...

    def record_leases_reaped(self, count: int) -> None: ...

    def record_queue_depth(self, project_id: UUID, depth_by_state: Mapping[str, int]) -> None: ...

    def record_gate(self, project_id: UUID, kind: str, outcome: str) -> None: ...

    def record_ledger_append(
        self, project_id: UUID, kind: str, duration_seconds: float
    ) -> None: ...

    def force_flush(self) -> bool: ...

    def shutdown(self) -> None: ...
