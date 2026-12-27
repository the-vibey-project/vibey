# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AcpHubClient` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.hub_tool_result import HubToolResult
    from vibey.application.engine.contracts.hub_turn import HubTurn
    from vibey.application.engine.contracts.ledger_page import LedgerPage
    from vibey.application.engine.contracts.session_event import SessionEvent
    from vibey.application.engine.contracts.session_record import SessionRecord
    from vibey.application.engine.contracts.session_summary import SessionSummary
    from vibey.domain.engine.models.hub_scope import HubScope


@runtime_checkable
class AcpHubClientInterface(Protocol):
    async def chat(self, message: str, *, project_id: UUID | None, request_id: str) -> HubTurn: ...

    async def call_tool(
        self, name: str, arguments: Mapping[str, Any], *, request_id: str
    ) -> HubToolResult: ...

    async def ledger_after(self, project_id: UUID, after: int, limit: int) -> LedgerPage: ...

    async def healthy(self) -> bool: ...

    async def create_session(self, session_id: str, cwd: str) -> None: ...

    async def append_event(
        self, session_id: str, seq: int, kind: str, payload: Mapping[str, Any]
    ) -> None: ...

    async def session_events(
        self, session_id: str, after: int, *, cwd: str
    ) -> tuple[SessionEvent, ...]: ...

    async def session_summary(self, session_id: str, *, cwd: str) -> SessionSummary: ...

    async def list_sessions(
        self, *, cwd: str | None, cursor: str | None
    ) -> tuple[tuple[SessionRecord, ...], str | None]: ...

    def agent_scopes(self) -> frozenset[HubScope]: ...
