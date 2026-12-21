# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.domain.claudeloop.models.authentication_failed import AuthenticationFailed
from vibey.domain.claudeloop.models.available import Available
from vibey.domain.claudeloop.models.credits_exhausted import CreditsExhausted
from vibey.domain.claudeloop.models.window_exhausted import WindowExhausted
from vibey.domain.claudeloop.services.backend_misconfigured import BackendMisconfigured
from vibey.domain.claudeloop.services.interfaces.capacity_support_interface import (
    CapacitySupportInterface,
)


class CapacitySupport(CapacitySupportInterface):
    """Capacity state — whether the account can currently spend a real turn, and why not
    if it can't. This is the typed replacement for regex-scraping stream-json for limit
    language."""

    CapacityState = (
        Available | WindowExhausted | CreditsExhausted | AuthenticationFailed | BackendMisconfigured
    )

    @staticmethod
    def is_waitable(state: CapacitySupport.CapacityState) -> bool:
        """Whether the run loop should ever schedule a wait/probe cycle for this state.
        AuthenticationFailed and BackendMisconfigured must abort outright: neither
        credentials nor a missing model are fixed by a clock."""
        return not isinstance(state, (AuthenticationFailed, BackendMisconfigured))
