# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AutoModelDecision` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.claudeloop.models.model_effort_profile import ModelEffortProfile


@runtime_checkable
class AutoModelDecisionInterface(Protocol):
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
        aliases: Any = ...,
    ) -> AutoModelDecisionInterface:
        """Return a new profile when auto policy fires; None when no change."""
        ...
