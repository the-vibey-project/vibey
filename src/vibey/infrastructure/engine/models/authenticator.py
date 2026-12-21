# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final

from vibey.application.engine.contracts.hub_principal import HubPrincipal
from vibey.domain.engine.models.hub_scope import HubScope


class Authenticator:
    """Who a request to the hub comes from.

    An authenticator reads a request and names its principal, or `None` when the request
    proves nothing -- and `None` is refused (401) before any route runs. `HubRequest` carries
    the whole request, body included, so an authenticator that verifies a signature over the
    body (a paired device's, ADR-0067) sees exactly the bytes the route will read.

    `LocalTokenAuthenticator` admits the host's own token (`local_token.py`) and names the
    host principal, which holds every scope. `FirstOf` asks several in turn.
    """

    HOST_PRINCIPAL: Final = HubPrincipal(name="host", scopes=frozenset(HubScope))

    """The account that runs vibey, reaching the hub with its own token: every scope."""

    BEARER: Final = "bearer "
