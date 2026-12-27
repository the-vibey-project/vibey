# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from vibey.infrastructure.gh.services.interfaces.slot_decision_interface import (
    SlotDecisionInterface,
)


@dataclass(frozen=True)
class SlotDecision(SlotDecisionInterface):
    """How many runs of the model may run at once here, and why."""

    runs: int
    reason: str
    recalibrate: bool = False
    refused: bool = False
    notes: tuple[str, ...] = field(default=())

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "notes": list(self.notes)}
