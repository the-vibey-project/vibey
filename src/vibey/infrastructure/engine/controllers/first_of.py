# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.infrastructure.engine.contracts.hub_request import HubRequest
from vibey.infrastructure.engine.controllers.interfaces.first_of_interface import FirstOfInterface
from vibey.infrastructure.engine.services.interfaces.hub_authenticator_interface import (
    HubAuthenticatorInterface,
)


class FirstOf(FirstOfInterface):
    """The first principal any of `authenticators` names, asked in order.

    Declared by `interfaces/authenticator_interface.py::HubAuthenticatorInterface`."""

    def __init__(self, authenticators: Sequence[HubAuthenticatorInterface]) -> None:
        self._authenticators = tuple(authenticators)

    async def authenticate(self, request: HubRequest) -> HubPrincipal | None:
        for authenticator in self._authenticators:
            principal = await authenticator.authenticate(request)
            if principal is not None:
                return principal
        return None
