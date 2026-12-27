# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import UUID, uuid4

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.config import Config
from vibey.infrastructure.engine.services.exporter_relay import ExporterRelay
from vibey.infrastructure.engine.services.interfaces.telemetry_exporter_interface import (
    TelemetryExporterInterface,
)
from vibey.infrastructure.engine.services.interfaces.telemetry_tracer_interface import (
    TelemetryTracerInterface,
)
from vibey.infrastructure.engine.services.span import Span


class TelemetryTracer(TelemetryTracerInterface):
    def __init__(
        self,
        max_spans: int = Config.DEFAULT_TELEMETRY_MAX_SPANS,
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
