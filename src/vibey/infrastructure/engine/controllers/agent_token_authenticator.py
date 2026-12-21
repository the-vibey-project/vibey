# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.infrastructure.bootstrap.services.security import Security
from vibey.infrastructure.engine.contracts.hub_request import HubRequest
from vibey.infrastructure.engine.controllers.interfaces.agent_token_authenticator_interface import (
    AgentTokenAuthenticatorInterface,
)
from vibey.infrastructure.engine.models.authenticator import Authenticator


class AgentTokenAuthenticator(AgentTokenAuthenticatorInterface):
    """Admits `Authorization: Bearer <the agent token>` as the `agent` principal, which holds
    only the scopes `[hub] agent_scopes` grants (ADR-0100).

    Declared by `interfaces/authenticator_interface.py::HubAuthenticatorInterface`."""

    def __init__(self, token: str, scopes: frozenset[HubScope]) -> None:
        if not token:
            raise ValueError("the agent token must not be empty")
        self._token = token
        self._principal = HubPrincipal(name=HubScopeSupport.AGENT_PRINCIPAL, scopes=scopes)

    async def authenticate(self, request: HubRequest) -> HubPrincipal | None:
        header = request.headers.get("authorization", "")
        if not header.lower().startswith(Authenticator.BEARER):
            return None
        if Security.compare_secrets(header[len(Authenticator.BEARER) :].strip(), self._token):
            return self._principal
        return None
