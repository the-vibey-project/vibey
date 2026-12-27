# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.phase_spend_interface import PhaseSpendInterface


@dataclass(frozen=True, slots=True)
class PhaseSpend(PhaseSpendInterface):
    """What a span of the ledger spent. See ``PhaseSpendInterface``."""

    dollars: float = 0.0
    turn_completed_events: int = 0
    budget_turns: int = 0

    def plus(self, other: PhaseSpendInterface) -> "PhaseSpend":
        """The sum of two spends. Never mutates either operand."""
        return PhaseSpend(
            dollars=self.dollars + other.dollars,
            turn_completed_events=self.turn_completed_events + other.turn_completed_events,
            budget_turns=self.budget_turns + other.budget_turns,
        )
