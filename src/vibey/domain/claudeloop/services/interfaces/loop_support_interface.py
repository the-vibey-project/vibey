# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LoopSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.continue_model import ContinueModel
    from vibey.domain.claudeloop.models.delay_then_send import DelayThenSend
    from vibey.domain.claudeloop.models.progress_wait_config import ProgressWaitConfig
    from vibey.domain.claudeloop.models.run_state import RunState
    from vibey.domain.claudeloop.models.wait_policy_config import WaitPolicyConfig
    from vibey.domain.claudeloop.models.wind_down import WindDown
    from vibey.domain.claudeloop.services.interfaces.budget_ledger_interface import (
        BudgetLedgerInterface,
    )


@runtime_checkable
class LoopSupportInterface(Protocol):
    @staticmethod
    def decide_progress_delay(
        *,
        verdict: ContinueModel,
        tree_changed: bool,
        now: datetime,
        streak: int,
        config: ProgressWaitConfig = ...,
    ) -> DelayThenSend | None:
        """When remaining_work is wait-only and the tree did not change, back off."""
        ...

    @staticmethod
    def start(ledger: BudgetLedgerInterface) -> RunState: ...

    @staticmethod
    def decide_preflight(
        state: RunState, capacity: Any, *, now: datetime, config: WaitPolicyConfig = ...
    ) -> tuple[RunState, Any]:
        """The very first thing a run does: check whether we're already mid-cooldown before spending a real attempt (mirrors preflight_wait() in the legacy script)."""
        ...

    @staticmethod
    def decide_after_turn(
        state: RunState,
        *,
        capacity: Any,
        verdict: Any,
        now: datetime,
        config: WaitPolicyConfig = ...,
        dollars: float = ...,
        wind_down: WindDown | None = ...,
    ) -> tuple[RunState, Any]:
        """Called once a real turn has completed. A capacity rejection always outranks a completion claim — a limit message truncating mid-response could coincidentally contain marker-like text, but hitting a real limit is never "done"."""
        ...

    @staticmethod
    def decide_after_probe(
        state: RunState, capacity: Any, *, now: datetime, config: WaitPolicyConfig = ...
    ) -> tuple[RunState, Any]:
        """Called once a throwaway probe turn has completed while waiting."""
        ...
