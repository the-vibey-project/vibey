# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Any

from vibey.domain.engine.models.acp_mode import AcpMode
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.models.modes import Modes
from vibey.domain.engine.models.unknown_mode import UnknownMode
from vibey.domain.engine.services.acp_settings import AcpSettings
from vibey.domain.engine.services.interfaces.acp_modes_interface import AcpModesInterface


class AcpModes(AcpModesInterface):
    """Declared by `interfaces/modes_interface.py`."""

    def __init__(self, settings: AcpSettings) -> None:
        self._offered = settings.modes

    def available(self) -> tuple[AcpMode, ...]:
        return tuple(Modes.MODE_CATALOGUE[mode_id] for mode_id in self._offered)

    def scopes_for(self, mode_id: str, agent_scopes: frozenset[HubScope]) -> frozenset[HubScope]:
        self._require(mode_id)
        return Modes.MODE_SCOPES[mode_id] & agent_scopes

    def admits(
        self,
        mode_id: str,
        *,
        scope: HubScope,
        session_scope: HubScope,
        agent_scopes: frozenset[HubScope],
    ) -> bool:
        return session_scope in self.scopes_for(mode_id, agent_scopes) and scope in agent_scopes

    def session_modes(self, current: str) -> dict[str, Any]:
        self._require(current)
        return {
            "currentModeId": current,
            "availableModes": [
                {"id": mode.id, "name": mode.name, "description": mode.description}
                for mode in self.available()
            ],
        }

    def _require(self, mode_id: str) -> None:
        if mode_id not in self._offered:
            offered = ", ".join(self._offered)
            raise UnknownMode(f"mode {mode_id!r} is not offered; the modes are: {offered}")
