# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence

from vibey.application.codexloop.contracts.turn_outcome import TurnOutcome
from vibey.application.codexloop.models.permission_mode import PermissionMode
from vibey.domain.codexloop.services.model_effort_profile import ModelEffortProfile
from vibey.infrastructure.codexloop.models.scripted_turn import ScriptedTurn
from vibey.infrastructure.codexloop.services.interfaces.scripted_agent_gateway_interface import (
    ScriptedAgentGatewayInterface,
)


class ScriptedAgentGateway(ScriptedAgentGatewayInterface):
    """Replays scripted turns for system harnesses."""

    def __init__(self, script: Sequence[ScriptedTurn]) -> None:
        self._script = list(script)
        self.sent_prompts: list[str] = []
        self.closed = False
        self.profiles: list[ModelEffortProfile] = []
        self.permission_modes: list[PermissionMode] = []
        self.cwds: list[str] = []
        self.resource_updates: list[Mapping[str, object]] = []
        self.tool_resolutions: list[tuple[str, bool, str]] = []

    async def send_turn(self, prompt: str) -> TurnOutcome:
        self.sent_prompts.append(prompt)
        if not self._script:
            raise IndexError(f"ScriptedAgentGateway: no turns left (prompt={prompt!r})")
        turn = self._script.pop(0)
        return TurnOutcome(
            signals=turn.signals,
            thread_id=turn.thread_id,
            cost_dollars=turn.cost_dollars,
        )

    async def close(self) -> None:
        self.closed = True

    async def set_profile(self, profile: ModelEffortProfile) -> None:
        self.profiles.append(profile)

    async def set_permission_mode(self, mode: PermissionMode) -> None:
        self.permission_modes.append(mode)

    async def set_cwd(self, path: str) -> None:
        self.cwds.append(path)

    async def set_session_resources(self, resources: Mapping[str, object]) -> None:
        self.resource_updates.append(resources)

    def resolve_tool_approval(self, request_id: str, *, allow: bool, reason: str = "") -> bool:
        self.tool_resolutions.append((request_id, allow, reason))
        return allow
