# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.application.claudeloop.services.interfaces.null_event_sink_interface import (
    NullEventSinkInterface,
)


class _NullEventSink(NullEventSinkInterface):
    def emit(self, event_type: str, payload: dict[str, Any] | None = None) -> None:
        del event_type, payload

    def bind(
        self,
        *,
        session_id: str | None = None,
        attempt: int | None = None,
        phase: str | None = None,
        trace_id: str | None = None,
        turn_id: str | None = None,
    ) -> None:
        del session_id, attempt, phase, trace_id, turn_id
