# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from vibey.domain.codexloop.models.drain import Drain
from vibey.domain.codexloop.models.finish import Finish
from vibey.domain.codexloop.models.loop_outcome import LoopOutcome
from vibey.domain.codexloop.models.run_state import RunState
from vibey.domain.codexloop.services.budget_ledger import BudgetLedger
from vibey.domain.codexloop.services.codexloop_loop import CodexloopLoop
from vibey.domain.codexloop.services.control_support import ControlSupport
from vibey.domain.codexloop.services.interfaces.run_loop_state_machine_interface import (
    RunLoopStateMachineInterface,
)


class RunLoopStateMachine(RunLoopStateMachineInterface):
    """Total function over run state, capacity, completion, budget, and controls."""

    def advance(
        self,
        state: RunState,
        outcome: LoopOutcome,
        now: datetime,
        ledger: BudgetLedger,
        controls: Sequence[ControlSupport.ControlCommand],
    ) -> tuple[RunState, CodexloopLoop.Decision]:
        if state in CodexloopLoop._TERMINAL:
            return CodexloopLoop._stay_terminal(state)

        if state is RunState.Stopping:
            return RunState.Failed, Finish(success=False, reason="stop")

        if CodexloopLoop._has_stop(controls):
            return RunState.Stopping, Drain()

        if outcome.deadline_exceeded and state in CodexloopLoop._DEADLINE_STATES:
            return RunState.Failed, Finish(success=False, reason="max_wait")

        return CodexloopLoop._route_capacity(state, outcome, now, ledger)
