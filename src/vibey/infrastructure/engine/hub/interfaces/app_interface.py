# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract behind building the hub's HTTP app.

Mirrors `vibey/infrastructure/hub/app.py` (ADR-0016). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from fastapi import FastAPI

    from vibey.application.engine.acp.interfaces.acp_session_service_interface import (
        AcpSessionServiceInterface,
    )
    from vibey.application.engine.hub.interfaces.hub_inputs_service_interface import (
        HubInputsServiceInterface,
    )
    from vibey.application.engine.hub.interfaces.hub_service_interface import HubServiceInterface
    from vibey.application.engine.hub.interfaces.web_tools_service_interface import (
        WebToolsServiceInterface,
    )
    from vibey.application.engine.interfaces.remote_command import RemoteCommandServiceInterface
    from vibey.domain.engine.interfaces.run_ownership_interface import RunOwnershipInterface
    from vibey.infrastructure.engine.hub.interfaces.authenticator_interface import (
        HubAuthenticatorInterface,
    )
    from vibey.infrastructure.engine.hub.interfaces.live_interface import (
        LedgerAnnouncementsInterface,
    )
    from vibey.infrastructure.engine.hub.interfaces.pairing_interface import HubPairingInterface


@runtime_checkable
class HubAppFactoryInterface(Protocol):
    """Builds the hardened, versioned hub app over a service."""

    def build(
        self,
        service: HubServiceInterface,
        *,
        authenticator: HubAuthenticatorInterface,
        allowed_hosts: frozenset[str],
        ready: Callable[[], Awaitable[bool]],
        live: LedgerAnnouncementsInterface,
        pairing: HubPairingInterface | None = None,
        workflows: RemoteCommandServiceInterface | None = None,
        runs: RunOwnershipInterface | None = None,
        acp_sessions: AcpSessionServiceInterface | None = None,
        web: WebToolsServiceInterface | None = None,
        inputs: HubInputsServiceInterface | None = None,
    ) -> FastAPI:
        """The app: Host allowlist, security headers, no CORS, principal before route. The
        workflows routes are offered only with both `workflows` and `runs`, the key their
        request ids are bound to their starters under; the ACP session routes only with
        `acp_sessions`; the web search and fetch routes only with `web` (ADR-0102); the run-input routes only with `inputs` (ADR-0108)."""
        ...
