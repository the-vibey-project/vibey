# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AcpJournalingChannel` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AcpJournalingChannelInterface(Protocol):
    @property
    def client_capabilities(self) -> Mapping[str, Any]: ...

    async def notify_update(self, session_id: str, update: Mapping[str, Any]) -> None: ...

    async def request_permission(
        self,
        session_id: str,
        tool_call: Mapping[str, Any],
        options: Sequence[Mapping[str, Any]],
        *,
        timeout: float,
    ) -> str | None: ...

    def cancel_permissions(self, session_id: str) -> tuple[str, ...]: ...
