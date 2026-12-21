# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass, field

from vibey.domain.claudeloop.models.structured_verdict import StructuredVerdict
from vibey.domain.claudeloop.services.turn_signals import TurnSignals


@dataclass(frozen=True, slots=True)
class ScriptedTurn:
    signals: TurnSignals = field(default_factory=TurnSignals)
    verdict: StructuredVerdict | None = None
    output_text: str = ""
    session_id: str = "scripted-session"
    cost_usd: float = 0.0
    raw_events: tuple[dict[str, object], ...] = ()
