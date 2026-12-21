# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JsonlAuditLog` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class JsonlAuditLogInterface(Protocol):
    def bind(self, *, run_id: str | None = ..., session_id: str | None = ...) -> None: ...

    def record(self, event_type: str, payload: dict[str, Any]) -> None: ...
