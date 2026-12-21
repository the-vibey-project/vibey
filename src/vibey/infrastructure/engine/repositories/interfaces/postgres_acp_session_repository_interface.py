# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresAcpSessionRepository` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.session_event import SessionEvent
    from vibey.application.engine.contracts.session_record import SessionRecord
    from vibey.application.engine.contracts.session_summary import SessionSummary


@runtime_checkable
class PostgresAcpSessionRepositoryInterface(Protocol):
    async def create(self, session_id: str, cwd: str, created_by: str, *, limit: int) -> bool: ...

    async def append(
        self, session_id: str, seq: int, kind: str, payload: Mapping[str, Any], *, limit: int
    ) -> bool: ...

    async def events_after(
        self, session_id: str, after: int, limit: int
    ) -> tuple[SessionEvent, ...]: ...

    async def list(
        self, created_by: str, *, cwd: str | None, cursor: tuple[datetime, str] | None, limit: int
    ) -> tuple[SessionRecord, ...]: ...

    async def owner(self, session_id: str) -> tuple[str, str] | None: ...

    async def summary(self, session_id: str) -> SessionSummary: ...
