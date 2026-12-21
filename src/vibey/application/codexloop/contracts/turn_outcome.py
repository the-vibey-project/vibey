# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.application.codexloop.contracts.token_usage import TokenUsage
from vibey.domain.codexloop.models.turn_signals import TurnSignals


@dataclass(frozen=True, slots=True)
class TurnOutcome:
    signals: TurnSignals | None = None
    usage: TokenUsage | None = None
    exit_code: int | None = None
    thread_id: str | None = None
    cost_dollars: float = 0.0
