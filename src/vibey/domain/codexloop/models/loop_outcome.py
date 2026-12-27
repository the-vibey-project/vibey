# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.wind_down import WindDown
from vibey.domain.codexloop.services.codexloop_capacity import CodexloopCapacity
from vibey.domain.codexloop.services.codexloop_completion import CodexloopCompletion


@dataclass(frozen=True, slots=True)
class LoopOutcome:
    """Domain-side turn/probe result. Application TurnOutcome is not imported."""

    capacity: CodexloopCapacity.CapacityState
    completion: CodexloopCompletion.CompletionVerdict | None = None
    deadline_exceeded: bool = False
    wind_down: WindDown | None = None
