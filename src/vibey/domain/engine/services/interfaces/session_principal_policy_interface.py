# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.hub_action import HubAction
    from vibey.domain.engine.services.interfaces.session_principal_interface import (
        SessionPrincipalInterface,
    )


@runtime_checkable
class SessionPrincipalPolicyInterface(Protocol):
    """Decides what a session principal may do, and when. Pure; `now` is passed in."""

    def permits(self, principal: SessionPrincipalInterface, action: HubAction, now: float) -> bool:
        """True only for an action the principal's scopes cover, and only before `expires_at`
        (expiry is exclusive)."""
        ...

    def expired(self, principal: SessionPrincipalInterface, now: float) -> bool:
        """True from `expires_at` on: the complement of the time half of `permits`."""
        ...

    def names_session(self, name: str) -> bool:
        """True when `name` is a session principal's: `session:` and an id after it. Never a
        device's (`device:`), the agent's or the host's."""
        ...
