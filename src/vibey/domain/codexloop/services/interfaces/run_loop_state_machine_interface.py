# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunLoopStateMachine` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.codexloop.models.loop_outcome import LoopOutcome
    from vibey.domain.codexloop.models.run_state import RunState
    from vibey.domain.codexloop.services.interfaces.budget_ledger_interface import (
        BudgetLedgerInterface,
    )


@runtime_checkable
class RunLoopStateMachineInterface(Protocol):
    def advance(
        self,
        state: RunState,
        outcome: LoopOutcome,
        now: datetime,
        ledger: BudgetLedgerInterface,
        controls: Sequence[Any],
    ) -> tuple[RunState, Any]: ...
