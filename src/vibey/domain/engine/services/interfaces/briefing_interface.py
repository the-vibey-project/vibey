# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Briefing` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.handoff_brief import HandoffBrief
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class BriefingInterface(Protocol):
    @staticmethod
    def build_deterministic_brief(
        events: Sequence[LedgerEvent],
        *,
        objective: str = ...,
        spec_constraints: Sequence[str] = ...,
        invariants: Sequence[str] = ...,
        style_rules: Sequence[str] = ...,
    ) -> HandoffBrief: ...
