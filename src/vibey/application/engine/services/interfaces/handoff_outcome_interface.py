# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HandoffOutcome` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.brief_producer_interface import (
        BriefProducerInterface,
    )
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.services.interfaces.budget_ledger_interface import (
        BudgetLedgerInterface,
    )
    from vibey.domain.engine.services.interfaces.ledger_ref_interface import LedgerRefInterface


@runtime_checkable
class HandoffOutcomeInterface(Protocol):
    @staticmethod
    async def produce_and_verify_handoff(
        *,
        producer: BriefProducerInterface,
        ledger: Sequence[LedgerEvent],
        ref: LedgerRefInterface,
        budget: BudgetLedgerInterface,
        spec_constraints: Sequence[str] = ...,
    ) -> HandoffOutcomeInterface: ...
