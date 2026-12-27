# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SessionTokenAuthenticator` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.hub_principal import HubPrincipal
    from vibey.infrastructure.engine.contracts.hub_request import HubRequest


@runtime_checkable
class SessionTokenAuthenticatorInterface(Protocol):
    async def authenticate(self, request: HubRequest) -> HubPrincipal | None: ...
