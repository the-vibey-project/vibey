# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from vibey.application.claudeloop.contracts.turn_outcome import TurnOutcome
from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile
from vibey.infrastructure.claudeloop.models.scripted_turn import ScriptedTurn
from vibey.infrastructure.claudeloop.services.interfaces.scripted_agent_gateway_interface import (
    ScriptedAgentGatewayInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.services.scripted import Scripted


class ScriptedAgentGateway(ScriptedAgentGatewayInterface):
    """Replays scripted turns; optionally emits raw_events via on_event."""

    def __init__(
        self,
        script: list[ScriptedTurn],
        *,
        on_event: Scripted.OnEvent | None = None,
    ) -> None:
        self._script = list(script)
        self._on_event = on_event
        self.sent_prompts: list[str] = []
        self.closed = False
        self.profiles: list[ModelEffortProfile] = []
        self.permission_modes: list[str] = []
        self.cwds: list[str] = []
        self.resource_updates: list[dict[str, Any]] = []
        self.tool_resolutions: list[tuple[str, bool, str]] = []

    async def set_profile(self, profile: ModelEffortProfile) -> None:
        from vibey.infrastructure.claudeloop.services.scripted import Scripted

        self.profiles.append(profile)
        Scripted._logger().info(
            "model.profile_changed",
            model=profile.model,
            effort=profile.effort,
            preset=profile.preset,
        )

    async def set_permission_mode(self, mode: str) -> None:
        self.permission_modes.append(mode)

    async def set_cwd(self, cwd: str) -> None:
        self.cwds.append(cwd)

    async def set_session_resources(self, **kwargs: Any) -> None:
        self.resource_updates.append(dict(kwargs))

    def resolve_tool_approval(self, request_id: str, *, allow: bool, reason: str = "") -> bool:
        self.tool_resolutions.append((request_id, allow, reason))
        return True

    async def send_turn(self, prompt_text: str) -> TurnOutcome:
        self.sent_prompts.append(prompt_text)
        if not self._script:
            raise IndexError(
                f"ScriptedAgentGateway: no turns left in script (prompt={prompt_text!r})"
            )
        turn = self._script.pop(0)
        if self._on_event is not None:
            for event in turn.raw_events:
                self._on_event(dict(event))
        return TurnOutcome(
            signals=turn.signals,
            verdict=turn.verdict,
            output_text=turn.output_text,
            session_id=turn.session_id,
            cost_usd=turn.cost_usd,
            raw_events=turn.raw_events,
        )

    async def close(self) -> None:
        self.closed = True
