# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.application.codexloop.contracts.probe_result import ProbeResult
from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.domain.codexloop.services.classify import Classify
from vibey.infrastructure.codexloop.services.interfaces.scripted_capacity_probe_interface import (
    ScriptedCapacityProbeInterface,
)


class ScriptedCapacityProbe(ScriptedCapacityProbeInterface):
    def __init__(self, script: Sequence[TurnSignals]) -> None:
        self._script = list(script)
        self.calls = 0

    async def probe(self) -> ProbeResult:
        self.calls += 1
        if not self._script:
            raise IndexError("ScriptedCapacityProbe: no probes left in script")
        signals = self._script.pop(0)
        return ProbeResult(outcome=Classify.classify(signals), snapshot=signals.plan_windows)
