# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Data transfer objects passed between application/ and infrastructure/ adapters.
Not domain value objects — these carry the raw shape of one SDK interaction
before domain.classify.classify() and domain.completion.evaluate() reduce them
to CapacityState / CompletionVerdict."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.structured_verdict import StructuredVerdict
from vibey.domain.claudeloop.services.turn_signals import TurnSignals


@dataclass(frozen=True, slots=True)
class TurnOutcome:
    """What one real or probe turn produced, translated from raw SDK messages
    by infrastructure/agent/translate.py."""

    signals: TurnSignals
    verdict: StructuredVerdict | None
    output_text: str
    session_id: str | None
    cost_usd: float = 0.0
    raw_events: tuple[dict[str, object], ...] = ()
    # Token counts from ResultMessage.usage. Kept even when cost is recorded as
    # zero (a local backend), because they are the only evidence a turn did work.
    input_tokens: int = 0
    output_tokens: int = 0
