# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract behind building the hub's HTTP app.

Mirrors `vibey/infrastructure/hub/app.py` (ADR-0016). Interfaces declare; they never
consume.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.acp_session_service_interface import (
        AcpSessionServiceInterface,
    )
    from vibey.application.engine.services.interfaces.hub_inputs_service_interface import (
        HubInputsServiceInterface,
    )
    from vibey.application.engine.services.interfaces.hub_service_interface import (
        HubServiceInterface,
    )
    from vibey.application.engine.services.interfaces.remote_command_service_interface import (
        RemoteCommandServiceInterface,
    )
    from vibey.application.engine.services.interfaces.web_tools_service_interface import (
        WebToolsServiceInterface,
    )
    from vibey.domain.engine.services.interfaces.run_ownership_interface import (
        RunOwnershipInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.hub_authenticator_interface import (
        HubAuthenticatorInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.hub_pairing_interface import (
        HubPairingInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.ledger_announcements_interface import (
        LedgerAnnouncementsInterface,
    )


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
        pairing: HubPairingInterface | None = ...,
        workflows: RemoteCommandServiceInterface | None = ...,
        runs: RunOwnershipInterface | None = ...,
        acp_sessions: AcpSessionServiceInterface | None = ...,
        web: WebToolsServiceInterface | None = ...,
        inputs: HubInputsServiceInterface | None = ...,
    ) -> Any:
        """The app: Host allowlist, security headers, no CORS, principal before route. The
        workflows routes are offered only with both `workflows` and `runs`, the key their
        request ids are bound to their starters under; the ACP session routes only with
        `acp_sessions`; the web search and fetch routes only with `web` (ADR-0102); the run-input routes only with `inputs` (ADR-0108)."""
        ...
