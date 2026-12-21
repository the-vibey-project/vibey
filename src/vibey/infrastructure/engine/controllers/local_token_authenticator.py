# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.infrastructure.bootstrap.services.security import Security
from vibey.infrastructure.engine.contracts.hub_request import HubRequest
from vibey.infrastructure.engine.controllers.interfaces.local_token_authenticator_interface import (
    LocalTokenAuthenticatorInterface,
)
from vibey.infrastructure.engine.models.authenticator import Authenticator


class LocalTokenAuthenticator(LocalTokenAuthenticatorInterface):
    """Admits `Authorization: Bearer <the host's token>`, compared in constant time.

    Declared by `interfaces/authenticator_interface.py::HubAuthenticatorInterface`."""

    def __init__(self, token: str) -> None:
        if not token:
            raise ValueError("the hub token must not be empty")
        self._token = token

    async def authenticate(self, request: HubRequest) -> HubPrincipal | None:
        header = request.headers.get("authorization", "")
        if not header.lower().startswith(Authenticator.BEARER):
            return None
        # vibey_bootstrap's constant-time compare (the dogfood rule), not a second one.
        # Its `verify_api_key_header` is not used: it reads the key from the environment
        # and passes every request when that is unset -- fail-open, which a key file that
        # is always there, owner-only, does not need to risk (ADR-0067).
        if Security.compare_secrets(header[len(Authenticator.BEARER) :].strip(), self._token):
            return Authenticator.HOST_PRINCIPAL
        return None
