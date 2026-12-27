# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.claudeloop.contracts.turn_outcome import TurnOutcome
from vibey.domain.claudeloop.services.turn_signals import TurnSignals
from vibey.infrastructure.claudeloop.services.interfaces.scripted_capacity_probe_interface import (
    ScriptedCapacityProbeInterface,
)


class ScriptedCapacityProbe(ScriptedCapacityProbeInterface):
    def __init__(self, script: list[TurnSignals]) -> None:
        self._script = list(script)

    async def probe(self) -> TurnOutcome:
        if not self._script:
            raise IndexError("ScriptedCapacityProbe: no probes left in script")
        signals = self._script.pop(0)
        return TurnOutcome(signals=signals, verdict=None, output_text="", session_id=None)
