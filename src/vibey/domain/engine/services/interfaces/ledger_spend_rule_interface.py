# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.services.interfaces.phase_spend_interface import PhaseSpendInterface


@runtime_checkable
class LedgerSpendRuleInterface(Protocol):
    """Which ledger events are spend, and how much each one spent."""

    def spend_of(self, event: LedgerEvent) -> PhaseSpendInterface | None:
        """What one event spent, or None if it is not a spend event at all."""
        ...

    def spend_of_payload(
        self, kind: str, payload: Mapping[str, object]
    ) -> PhaseSpendInterface | None:
        """The same rule for an event not yet persisted to the ledger."""
        ...
