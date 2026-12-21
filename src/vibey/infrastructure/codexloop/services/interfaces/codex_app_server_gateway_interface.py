# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CodexAppServerGateway` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.codexloop.contracts.turn_outcome import TurnOutcome
    from vibey.application.codexloop.models.permission_mode import PermissionMode
    from vibey.domain.codexloop.services.interfaces.model_effort_profile_interface import (
        ModelEffortProfileInterface,
    )


@runtime_checkable
class CodexAppServerGatewayInterface(Protocol):
    async def probe_capabilities(self) -> bool:
        """Return True when initialize + initialized succeed."""
        ...

    async def send_turn(self, prompt: str) -> TurnOutcome: ...

    async def interrupt_turn(self) -> None:
        """True mid-turn stop via ``turn/interrupt``."""
        ...

    async def steer_turn(self, text: str) -> None:
        """Inject an operator prompt into the running turn via ``turn/steer``."""
        ...

    async def close(self) -> None: ...

    async def set_profile(self, profile: ModelEffortProfileInterface) -> None: ...

    async def set_permission_mode(self, mode: PermissionMode) -> None: ...

    async def set_cwd(self, path: str) -> None: ...

    async def set_session_resources(self, resources: Mapping[str, object]) -> None: ...

    def resolve_tool_approval(self, request_id: str, *, allow: bool, reason: str = ...) -> bool: ...
