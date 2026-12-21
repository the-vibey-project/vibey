# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.claudeloop.services.turn_signals import TurnSignals


@dataclass(frozen=True, slots=True)
class ProbeResult:
    signals: TurnSignals
    at: datetime
