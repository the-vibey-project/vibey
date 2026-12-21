# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Final

from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.interfaces.capacity_signal_classifier_interface import (
    CapacitySignalClassifierInterface,
)


class CapacitySignalClassifier(CapacitySignalClassifierInterface):
    """Maps a Claude Code `StopFailure` error type onto a capacity state."""

    WINDOW_ERRORS: Final = frozenset({"rate_limit"})
    CREDIT_ERRORS: Final = frozenset({"billing_error"})
    AUTH_ERRORS: Final = frozenset(
        {"authentication_failed", "oauth_org_not_allowed", "account_on_hold"}
    )

    def classify(self, error: str, detail: str = "") -> EngineCapacity.CapacityState:
        if error in self.WINDOW_ERRORS:
            return WindowExhausted(resets_at=None, rate_limit_type=error)
        if error in self.CREDIT_ERRORS:
            # No resets_at: a credits balance has no clock (CLAUDE.md, non-negotiable).
            return CreditsExhausted()
        if error in self.AUTH_ERRORS:
            return AuthenticationFailed(detail=detail or error)
        return Available()
