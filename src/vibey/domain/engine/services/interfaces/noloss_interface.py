# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Noloss` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.gate_mode import GateMode
    from vibey.domain.engine.models.gate_result import GateResult
    from vibey.domain.engine.models.handoff_brief import HandoffBrief
    from vibey.domain.engine.models.ledger_event import LedgerEvent
    from vibey.domain.engine.services.interfaces.budget_ledger_interface import (
        BudgetLedgerInterface,
    )
    from vibey.domain.engine.services.interfaces.ledger_ref_interface import LedgerRefInterface


@runtime_checkable
class NolossInterface(Protocol):
    @staticmethod
    def verify(
        *,
        ledger: Sequence[LedgerEvent],
        brief: HandoffBrief,
        ref: LedgerRefInterface,
        budget: BudgetLedgerInterface,
        spec_constraints: Sequence[str] = ...,
        mode: GateMode = ...,
        attempts: int = ...,
    ) -> GateResult:
        """Pure. No model call. This function is the reason rotation is safe."""
        ...
