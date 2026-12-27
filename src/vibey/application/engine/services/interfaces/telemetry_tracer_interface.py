# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.telemetry_span_interface import (
        TelemetrySpanInterface,
    )
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.phase import Phase


@runtime_checkable
class TelemetryTracerInterface(Protocol):
    """Tracing port used by the application orchestration paths."""

    def trace_job(
        self,
        *,
        project_id: UUID,
        cycle: int,
        phase: Phase | str,
        job_kind: str,
        engine_id: EngineId | str | None = ...,
        effort: Effort | str | None = ...,
        **extra_attributes: object,
    ) -> AbstractContextManager[TelemetrySpanInterface]: ...

    def trace_turn(
        self,
        *,
        engine_id: EngineId | str | None = ...,
        turn_number: int | None = ...,
        **extra_attributes: object,
    ) -> AbstractContextManager[TelemetrySpanInterface]: ...

    def trace_handoff(
        self,
        *,
        from_engine: EngineId | str | None = ...,
        to_engine: EngineId | str | None = ...,
        **extra_attributes: object,
    ) -> AbstractContextManager[TelemetrySpanInterface]: ...
