# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.hub_action import HubAction
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.interfaces.session_principal_interface import (
    SessionPrincipalInterface,
)
from vibey.domain.engine.services.interfaces.session_principal_policy_interface import (
    SessionPrincipalPolicyInterface,
)


class SessionPrincipalPolicy(SessionPrincipalPolicyInterface):
    """What a session principal may do, and until when. Pure.

    Declared by `interfaces/session_principal_interface.py::SessionPrincipalPolicyInterface`."""

    def permits(self, principal: SessionPrincipalInterface, action: HubAction, now: float) -> bool:
        """True only when the principal has not expired and the hub's scope policy says its
        scopes cover `action` -- for a session principal, `WEB_SEARCH` and `WEB_FETCH`."""
        return not self.expired(principal, now) and HubScopeSupport.hub_scopes().permits(
            principal.scopes, action
        )

    def expired(self, principal: SessionPrincipalInterface, now: float) -> bool:
        """True from the expiry instant on (`now >= expires_at`)."""
        return now >= principal.expires_at

    def names_session(self, name: str) -> bool:
        """True for `session:` and an id after it: the one rule a session principal's name is
        held to, which the hub asks to tell a session from the host, the agent or a device."""
        from vibey.domain.engine.services.session_principal import SessionPrincipal

        return (
            name.startswith(SessionPrincipal.SESSION_PRINCIPAL_PREFIX)
            and name != SessionPrincipal.SESSION_PRINCIPAL_PREFIX
        )
