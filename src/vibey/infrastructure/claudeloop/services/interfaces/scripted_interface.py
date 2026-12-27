# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Scripted` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.claudeloop.models.agent_script import AgentScript
    from vibey.infrastructure.claudeloop.services.interfaces.scripted_agent_gateway_interface import (
        ScriptedAgentGatewayInterface,
    )
    from vibey.infrastructure.claudeloop.services.interfaces.scripted_capacity_probe_interface import (
        ScriptedCapacityProbeInterface,
    )


@runtime_checkable
class ScriptedInterface(Protocol):
    @staticmethod
    def load_agent_script(path: Path | str) -> AgentScript: ...

    @staticmethod
    def resolve_test_agent_from_env(
        *, on_event: Any | None = ...
    ) -> tuple[ScriptedAgentGatewayInterface, ScriptedCapacityProbeInterface] | None:
        """Return scripted adapters when the test gate is fully enabled."""
        ...
