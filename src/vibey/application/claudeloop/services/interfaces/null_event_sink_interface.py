# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `_NullEventSink` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class NullEventSinkInterface(Protocol):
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
