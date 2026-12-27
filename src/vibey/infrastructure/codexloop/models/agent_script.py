# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.infrastructure.codexloop.models.scripted_turn import ScriptedTurn


@dataclass(frozen=True, slots=True)
class AgentScript:
    probes: tuple[TurnSignals, ...]
    turns: tuple[ScriptedTurn, ...]
