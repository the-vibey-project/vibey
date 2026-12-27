# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An `EternityGateInterface` that reads no host: one lane, held by nothing but itself."""

from __future__ import annotations

from vibey.application.engine.services.interfaces.eternity_gate_interface import (
    EternityGateInterface,
)
from vibey.domain.engine.models.eternity_hold import EternityHold


class InMemoryEternityGate(EternityGateInterface):
    """Admits one lane at a time; `worked` records what each release said."""

    def __init__(self, *, hold: EternityHold | None = None) -> None:
        self._hold = hold
        self.held = False
        self.worked: list[bool] = []

    def admit(self) -> EternityHold | None:
        if self._hold is not None:
            return self._hold
        if self.held:
            return EternityHold("lane", "this worker's one lane is busy")
        self.held = True
        return None

    def release(self, *, worked: bool) -> None:
        if not self.held:
            return
        self.held = False
        self.worked.append(worked)
