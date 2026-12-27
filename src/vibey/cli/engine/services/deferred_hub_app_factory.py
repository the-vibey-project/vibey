# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from vibey.application.engine.services.interfaces.acp_session_service_interface import (
    AcpSessionServiceInterface,
)
from vibey.application.engine.services.interfaces.hub_inputs_service_interface import (
    HubInputsServiceInterface,
)
from vibey.application.engine.services.interfaces.hub_service_interface import HubServiceInterface
from vibey.application.engine.services.interfaces.remote_command_service_interface import (
    RemoteCommandServiceInterface,
)
from vibey.application.engine.services.interfaces.web_tools_service_interface import (
    WebToolsServiceInterface,
)
from vibey.cli.engine.services.interfaces.deferred_hub_app_factory_interface import (
    DeferredHubAppFactoryInterface,
)
from vibey.domain.engine.services.interfaces.run_ownership_interface import RunOwnershipInterface
from vibey.infrastructure.engine.services.interfaces.hub_authenticator_interface import (
    HubAuthenticatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_pairing_interface import (
    HubPairingInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_announcements_interface import (
    LedgerAnnouncementsInterface,
)

if TYPE_CHECKING:
    from fastapi import FastAPI


class DeferredHubAppFactory(DeferredHubAppFactoryInterface):
    """Builds the hub app, importing FastAPI only when an app is actually built.

    FastAPI ships in the optional `hub` extra, and every `vibey` command imports this
    module, so `vibey --version` must not need it (the container image installs no extras).

    Declared by `infrastructure/hub/interfaces/app_interface.py::HubAppFactoryInterface`."""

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
    ) -> "FastAPI":
        from vibey.infrastructure.engine.controllers.engine_app import EngineApp

        return EngineApp.hub_app().build(
            service,
            authenticator=authenticator,
            allowed_hosts=allowed_hosts,
            ready=ready,
            live=live,
            pairing=pairing,
            workflows=workflows,
            runs=runs,
            acp_sessions=acp_sessions,
            web=web,
            inputs=inputs,
        )
