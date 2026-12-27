# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam of `infrastructure/otel.py` (ADR-0016). Interfaces declare; they never
consume."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, Any, Protocol
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.phase import Phase


class TelemetryTracerInterface(Protocol):
    """The in-process tracer: spans nest per asyncio context and finished ones are kept,
    the newest survive, up to a declared cap."""

    def start_span(
        self, name: str, *, parent_id: str | None = ..., attributes: dict[str, object] | None = ...
    ) -> AbstractContextManager[Any]: ...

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
    ) -> AbstractContextManager[Any]: ...

    def trace_turn(
        self,
        *,
        engine_id: EngineId | str | None = ...,
        turn_number: int | None = ...,
        **extra_attributes: object,
    ) -> AbstractContextManager[Any]: ...

    def trace_handoff(
        self,
        *,
        from_engine: EngineId | str | None = ...,
        to_engine: EngineId | str | None = ...,
        **extra_attributes: object,
    ) -> AbstractContextManager[Any]: ...

    def get_finished_spans(self) -> list[Any]: ...

    def clear(self) -> None: ...
