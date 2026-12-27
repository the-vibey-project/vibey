# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The vendor session seam: sending turns, probing capacity, and the
run-scoped resources attached to a session."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.contracts.turn_outcome import TurnOutcome
    from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile


@runtime_checkable
class AgentGatewayInterface(Protocol):
    """Wraps a live claude_agent_sdk.ClaudeSDKClient session. Deliberately NOT
    query() — see docs/architecture/decisions/0002-agent-sdk-over-subprocess.md
    for why query() cannot be used here (it raises after an error result and
    exits the process, where ClaudeSDKClient survives to be resumed)."""

    async def send_turn(self, prompt_text: str) -> TurnOutcome: ...

    async def close(self) -> None: ...

    async def set_profile(self, profile: ModelEffortProfile) -> None: ...

    async def set_permission_mode(self, mode: str) -> None: ...

    async def set_cwd(self, cwd: str) -> None: ...

    async def set_session_resources(self, **kwargs: Any) -> None: ...

    def resolve_tool_approval(self, request_id: str, *, allow: bool, reason: str = ...) -> bool: ...
