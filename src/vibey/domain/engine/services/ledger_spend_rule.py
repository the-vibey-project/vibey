# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.services.interfaces.ledger_spend_rule_interface import (
    LedgerSpendRuleInterface,
)
from vibey.domain.engine.services.phase_spend import PhaseSpend


class LedgerSpendRule(LedgerSpendRuleInterface):
    """Which ledger events are spend, and how much. See the module docstring:
    the one rule the budget brake, this projection, and the per-engine spend
    meter all apply."""

    def spend_of(self, event: LedgerEvent) -> PhaseSpend | None:
        """What one event spent, or None if it is not a spend event at all."""
        return self.spend_of_payload(event.kind.value, event.payload)

    def spend_of_payload(self, kind: str, payload: Mapping[str, object]) -> PhaseSpend | None:
        """The same rule, for an event not yet on the ledger: its kind as the
        ``EventKind`` value string and its payload. A BUILD job's engine
        events reach the ledger in this shape (``EngineEvent``), and the
        meter that charges them to an engine must not keep a second copy."""
        if kind == EventKind.TURN_COMPLETED:
            return PhaseSpend(
                dollars=self._dollars(payload.get("cost_usd")), turn_completed_events=1
            )
        if kind == EventKind.BUDGET_SPENT:
            raw_turns = payload.get("turns")
            return PhaseSpend(
                dollars=self._dollars(payload.get("dollars")),
                budget_turns=(
                    raw_turns
                    if isinstance(raw_turns, int) and not isinstance(raw_turns, bool)
                    else 0
                ),
            )
        return None

    @staticmethod
    def _dollars(raw: object) -> float:
        """A numeric field as dollars; anything else -- absent, a string, a
        ``bool`` -- is zero. A static method rather than a module function so
        the rule stays one class (ADR-0016)."""
        if isinstance(raw, int | float) and not isinstance(raw, bool):
            return float(raw)
        return 0.0
