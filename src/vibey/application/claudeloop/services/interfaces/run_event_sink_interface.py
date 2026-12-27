# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RunEventSinkInterface(Protocol):
    """Structured run events for watchers. bind() sets the ambient context."""

    def emit(self, event_type: str, payload: dict[str, Any] | None = ...) -> None: ...

    def bind(
        self,
        *,
        session_id: str | None = ...,
        attempt: int | None = ...,
        phase: str | None = ...,
        trace_id: str | None = ...,
        turn_id: str | None = ...,
    ) -> None: ...
