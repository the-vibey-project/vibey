# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ScriptedAgentGateway` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.contracts.turn_outcome import TurnOutcome
    from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile


@runtime_checkable
class ScriptedAgentGatewayInterface(Protocol):
    async def set_profile(self, profile: ModelEffortProfile) -> None: ...

    async def set_permission_mode(self, mode: str) -> None: ...

    async def set_cwd(self, cwd: str) -> None: ...

    async def set_session_resources(self, **kwargs: Any) -> None: ...

    def resolve_tool_approval(self, request_id: str, *, allow: bool, reason: str = ...) -> bool: ...

    async def send_turn(self, prompt_text: str) -> TurnOutcome: ...

    async def close(self) -> None: ...
