# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Automatic model/effort escalate and cost-aware downgrade — pure decisions."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile
from vibey.domain.claudeloop.services.interfaces.auto_model_decision_interface import (
    AutoModelDecisionInterface,
)
from vibey.domain.claudeloop.services.model_aliases import ModelAliases
from vibey.domain.claudeloop.services.model_profile_support import ModelProfileSupport


@dataclass(frozen=True, slots=True)
class AutoModelDecision(AutoModelDecisionInterface):
    profile: ModelEffortProfile | None
    reason: str | None = None

    @staticmethod
    def decide_auto_model(
        current: ModelEffortProfile,
        *,
        consecutive_no_progress: int,
        consecutive_progress: int,
        blocked: bool,
        dollars_spent: float,
        max_dollars: float | None,
        budget_downgrade_done: bool,
        operator_locked: bool,
        auto_enabled: bool,
        aliases: ModelAliases | None = None,
    ) -> AutoModelDecision:
        """Return a new profile when auto policy fires; None when no change.

        Escalate outranks downgrade in the same decision (hysteresis). Budget
        force-to-low is checked first among downgrades but still loses to escalate.
        """
        if not auto_enabled or operator_locked:
            return AutoModelDecision(profile=None)

        table = aliases or ModelAliases()

        escalate = blocked or consecutive_no_progress >= 2
        if escalate:
            nxt = ModelProfileSupport.escalate_profile(current, table)
            if nxt != current:
                reason = "escalate_blocked" if blocked else "escalate_stuck"
                return AutoModelDecision(profile=nxt, reason=reason)
            return AutoModelDecision(profile=None)

        if (
            max_dollars is not None
            and max_dollars > 0
            and not budget_downgrade_done
            and dollars_spent >= 0.8 * max_dollars
        ):
            low = ModelProfileSupport.profile_for_preset("low", table)
            if low != current:
                return AutoModelDecision(profile=low, reason="downgrade_budget")
            return AutoModelDecision(profile=None)

        if consecutive_progress >= 2:
            nxt = ModelProfileSupport.downgrade_profile(current, table)
            if nxt != current:
                return AutoModelDecision(profile=nxt, reason="downgrade_progress")

        return AutoModelDecision(profile=None)
