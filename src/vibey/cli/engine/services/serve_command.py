# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
import os
import socket
import time
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, cast

import asyncpg
import typer

from vibey.application.engine.services.acp_session_service import AcpSessionService
from vibey.application.engine.services.hub_inputs_service import HubInputsService
from vibey.application.engine.services.hub_service import HubService
from vibey.application.engine.services.interfaces.acp_session_repository_interface import (
    AcpSessionRepositoryInterface,
)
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
from vibey.application.engine.services.interfaces.run_inputs_service_interface import (
    RunInputsServiceInterface,
)
from vibey.application.engine.services.interfaces.web_audit_port_interface import (
    WebAuditPortInterface,
)
from vibey.application.engine.services.interfaces.web_fetch_port_interface import (
    WebFetchPortInterface,
)
from vibey.application.engine.services.interfaces.web_search_port_interface import (
    WebSearchPortInterface,
)
from vibey.application.engine.services.interfaces.web_tools_service_interface import (
    WebToolsServiceInterface,
)
from vibey.application.engine.services.session_token_lookup import SessionTokenLookup
from vibey.application.engine.services.web_tools_service import WebToolsService
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.errors import Errors
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.undeclared_exposure import UndeclaredExposure
from vibey.domain.engine.models.web_tool_settings import WebToolSettings
from vibey.domain.engine.services.acp_settings import AcpSettings
from vibey.domain.engine.services.hub_binding import HubBinding
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.interfaces.hub_binding_policy_interface import (
    HubBindingPolicyInterface,
)
from vibey.domain.engine.services.run_ownership import RunOwnership
from vibey.infrastructure.engine.controllers.agent_token_authenticator import (
    AgentTokenAuthenticator,
)
from vibey.infrastructure.engine.controllers.cli_project_lifecycle import CliProjectLifecycle
from vibey.infrastructure.engine.controllers.device_authenticator import DeviceAuthenticator
from vibey.infrastructure.engine.controllers.device_registry import DeviceRegistry
from vibey.infrastructure.engine.controllers.exposure_support import ExposureSupport
from vibey.infrastructure.engine.controllers.first_of import FirstOf
from vibey.infrastructure.engine.controllers.hub_certificate import HubCertificate
from vibey.infrastructure.engine.controllers.hub_pairing import HubPairing
from vibey.infrastructure.engine.controllers.lane_scanner import LaneScanner
from vibey.infrastructure.engine.controllers.ledger_announcements import LedgerAnnouncements
from vibey.infrastructure.engine.controllers.local_token_authenticator import (
    LocalTokenAuthenticator,
)
from vibey.infrastructure.engine.controllers.mdns_advertiser import MdnsAdvertiser
from vibey.infrastructure.engine.controllers.postgres_web_audit import PostgresWebAudit
from vibey.infrastructure.engine.controllers.serve_lock import ServeLock
from vibey.infrastructure.engine.controllers.server import Server
from vibey.infrastructure.engine.controllers.session_registry import SessionRegistry
from vibey.infrastructure.engine.controllers.session_token_authenticator import (
    SessionTokenAuthenticator,
)
from vibey.infrastructure.engine.controllers.settings_support import SettingsSupport
from vibey.infrastructure.engine.models.hub_settings import HubSettings
from vibey.infrastructure.engine.models.hub_tls import HubTls
from vibey.infrastructure.engine.models.lane_engine import LaneEngine
from vibey.infrastructure.engine.models.serving_record import ServingRecord
from vibey.infrastructure.engine.repositories.local_token_store import LocalTokenStore
from vibey.infrastructure.engine.repositories.postgres_acp_session_repository import (
    PostgresAcpSessionRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_search_repository import (
    PostgresLedgerSearchRepository,
)
from vibey.infrastructure.engine.repositories.postgres_pairing_ledger import PostgresPairingLedger
from vibey.infrastructure.engine.services.acp_settings_loader import AcpSettingsLoader
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.guarded_page_fetch import GuardedPageFetch
from vibey.infrastructure.engine.services.hub_web_search import HubWebSearch
from vibey.infrastructure.engine.services.interfaces.acp_settings_loader_interface import (
    AcpSettingsLoaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.advertisement_interface import (
    AdvertisementInterface,
)
from vibey.infrastructure.engine.services.interfaces.device_registry_interface import (
    DeviceRegistryInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_app_factory_interface import (
    HubAppFactoryInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_authenticator_interface import (
    HubAuthenticatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_certificate_interface import (
    HubCertificateInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_exposure_check_interface import (
    HubExposureCheckInterface,
)
from vibey.infrastructure.engine.services.interfaces.hub_server_interface import HubServerInterface
from vibey.infrastructure.engine.services.interfaces.hub_settings_loader_interface import (
    HubSettingsLoaderInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_announcements_interface import (
    LedgerAnnouncementsInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_names_interface import (
    LocalNamesInterface,
)
from vibey.infrastructure.engine.services.interfaces.mdns_advertiser_interface import (
    MdnsAdvertiserInterface,
)
from vibey.infrastructure.engine.services.interfaces.pairing_ledger_interface import (
    PairingLedgerInterface,
)
from vibey.infrastructure.engine.services.interfaces.serve_lock_interface import ServeLockInterface
from vibey.infrastructure.engine.services.interfaces.web_tool_settings_loader_interface import (
    WebToolSettingsLoaderInterface,
)
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger
from vibey.infrastructure.engine.services.web_tool_settings_loader import WebToolSettingsLoader

if TYPE_CHECKING:
    pass
from vibey.cli.engine.services.cli_hub_documents import CliHubDocuments
from vibey.cli.engine.services.interfaces.serve_command_interface import ServeCommandInterface


class ServeCommand(ServeCommandInterface):
    """Resolves where to listen, opens vibey, builds the hub, serves until stopped.

    Declared by `interfaces/serve_interface.py::ServeCommandInterface`."""

    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = CliComposition.composed,
        settings: HubSettingsLoaderInterface = SettingsSupport.hub_settings(),
        factory: HubAppFactoryInterface | None = None,
        binding: HubBindingPolicyInterface = HubBinding.hub_binding(),
        server: HubServerInterface = Server.hub_server(),
        names: LocalNamesInterface = Server.local_names(),
        config_path: Callable[[], Path] = lambda: Path.cwd() / "vibey.toml",
        now: Callable[[], float] = time.time,
        announcements: Callable[[], LedgerAnnouncementsInterface] = (
            lambda: LedgerAnnouncements(lambda: asyncpg.connect(BootstrapSupport.database_url()))
        ),
        exposure: HubExposureCheckInterface = ExposureSupport.hub_exposure(),
        devices: Callable[[Path], DeviceRegistryInterface] = DeviceRegistry,
        certificate: Callable[[Path], HubCertificateInterface] = HubCertificate,
        advertiser: MdnsAdvertiserInterface | None = None,
        pairing_ledger: Callable[[asyncpg.Pool], PairingLedgerInterface] = (PostgresPairingLedger),
        lock: Callable[[Path], ServeLockInterface] = ServeLock,
        acp_sessions: Callable[[asyncpg.Pool, AcpSettings], AcpSessionServiceInterface] = (
            lambda pool, acp: AcpSessionService(
                PostgresAcpSessionRepository(pool),
                HubScopeSupport.hub_scopes(),
                sessions_max=acp.sessions_max,
                session_events_max=acp.session_events_max,
            )
        ),
        acp_settings: AcpSettingsLoaderInterface = AcpSettingsLoader.acp_settings(),
        web_settings: WebToolSettingsLoaderInterface = WebToolSettingsLoader.web_settings(),
        user_config: Callable[[], Path] | None = None,
        hub_inputs: Callable[[AppResources], HubInputsServiceInterface] | None = None,
        web_tools: Callable[[asyncpg.Pool, WebToolSettings, Path], WebToolsServiceInterface] = (
            # The hub's state folder holds the session registry the worker writes: the hub
            # forgets an ended session's counters by it (SP-LOOPS Phase 6, Task 7).
            lambda pool, settings, state_dir: WebToolsService(
                search=HubWebSearch(),
                fetch=GuardedPageFetch(),
                audit=PostgresWebAudit(pool),
                settings=settings,
                session_registry=SessionRegistry(state_dir),
            )
        ),
    ) -> None:
        from vibey.cli.engine.services.serve import Serve

        if factory is None:
            factory = Serve.deferred_hub_app()
        self._acp_settings = acp_settings
        self._web_settings = web_settings
        # Read when the hub starts, so a test may stand in for the person's own file.
        self._user_config = user_config or (lambda: BootstrapSupport.acp_user_config())
        self._web_tools = web_tools
        # The run inputs the person's own `[inputs]` names, composed over the hub's open app
        # (ADR-0108); a test may stand in for them.
        self._hub_inputs = hub_inputs or self._person_inputs
        self._lock = lock
        self._acp_sessions = acp_sessions
        self._devices = devices
        self._certificate = certificate
        self._advertiser = advertiser if advertiser is not None else MdnsAdvertiser()
        self._pairing_ledger = pairing_ledger
        self._exposure = exposure
        self._open_app = open_app
        self._settings = settings
        self._factory = factory
        self._binding = binding
        self._server = server
        self._names = names
        self._config_path = config_path
        self._now = now
        self._announcements = announcements

    def openapi(self) -> str:
        """The OpenAPI 3.1 document, with no database: building the app calls no route,
        so the service it is built over is never asked anything."""
        app = self._factory.build(
            cast(HubServiceInterface, None),
            authenticator=LocalTokenAuthenticator("unused"),
            allowed_hosts=frozenset(),
            ready=self._never_ready,
            live=LedgerAnnouncements(self._never_connect),
            # Present only so their routes are documented; nothing calls them.
            acp_sessions=AcpSessionService(
                cast(AcpSessionRepositoryInterface, None), HubScopeSupport.hub_scopes()
            ),
            web=WebToolsService(
                search=cast(WebSearchPortInterface, None),
                fetch=cast(WebFetchPortInterface, None),
                audit=cast(WebAuditPortInterface, None),
                settings=WebToolSettings(),
            ),
            inputs=HubInputsService(cast(RunInputsServiceInterface, None)),
        )
        return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"

    async def run(self, *, host: str | None, port: int | None) -> None:
        try:
            settings = self._settings.load(self._config_path())
            # `[acp] sessions_max` and `session_events_max` bound what the hub keeps of ACP
            # sessions, so a bad value of either stops it here, as `[hub]` does; the editor's
            # keys in the same table are never read by the hub.
            acp = self._acp_settings.hub_settings(self._config_path())
            # `[web]` is the person's (their own vibey.toml); the folder's may only tighten it.
            web = self._web_settings.load_trusted(self._user_config(), self._config_path())
            bound = self._binding.resolve(host, lan_declared=settings.lan)
        except (ConfigError, UndeclaredExposure) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(Errors.EXIT_USAGE) from exc
        listen = port if port is not None else settings.port
        # One hub per user (#1186): every UI reaches the hub on this computer, so a second
        # one would split the paired devices and the port. The lock is held until exit.
        lock = self._lock(settings.state_dir)
        if not lock.acquire():
            holder = lock.holder()
            by = f" (pid {holder})" if holder is not None else ""
            typer.echo(
                f"a hub is already running on this computer{by}: there is one hub per user. "
                "See `vibey hub status`; `vibey hub stop` stops it.",
                err=True,
            )
            raise typer.Exit(1)
        try:
            await self._serve(settings, bound, listen, acp, web)
        finally:
            lock.release()

    async def _serve(
        self,
        settings: HubSettings,
        bound: str,
        listen: int,
        acp: AcpSettings,
        web: WebToolSettings,
    ) -> None:
        # The port first, before anything opens and before the record names it: a record is
        # only ever written for a port this hub already holds (SP-ACP Task 11b, review S-1).
        try:
            sockets = self._server.bind(bound, listen)
        except OSError as exc:
            typer.echo(
                f"could not listen on {self._shown(bound)}:{listen}: {exc.strerror or exc}",
                err=True,
            )
            raise typer.Exit(1) from exc
        try:
            await self._serve_on(settings, bound, sockets, acp, web)
        finally:
            # Only now, the record cleared (`_serve_on`'s own finally): until here these keep
            # the port, though uvicorn closed its duplicates first thing as it stopped.
            for sock in sockets:
                sock.close()

    async def _serve_on(
        self,
        settings: HubSettings,
        bound: str,
        sockets: list[socket.socket],
        acp: AcpSettings,
        web: WebToolSettings,
    ) -> None:
        # The port the sockets hold: the one asked for, or the system's pick for port 0.
        from vibey.cli.engine.services.cli_hub_probes import CliHubProbes

        listen = int(sockets[0].getsockname()[1])
        store = LocalTokenStore(settings.state_dir)
        try:
            token = store.token()
            agent = store.agent_token() if settings.agent_scopes else None
            # Workflows request ids are minted under this key, so a device reads back only
            # the runs it started; kept on disk, a restarted hub still recognises them.
            runs = RunOwnership(store.run_key())
        except (PermissionError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(1) from exc
        names = self._names.names(bound) | settings.names if settings.lan else frozenset()
        allowed = self._binding.allowed_hosts(listen, names)
        scanner = LaneScanner(
            engines=[
                LaneEngine(d.engine_id.value, d.state_dir)
                for d in ClaudeloopLocalDescriptors.all_descriptors()
            ],
            roots=settings.lane_roots or (self._config_path().parent,),
            now=self._now,
        )
        live = self._announcements()
        registry = self._devices(settings.state_dir)
        # TLS, the pinned certificate and the mDNS advertisement only on a declared LAN:
        # on loopback nothing crosses a network, and nothing is announced (10.f).
        tls = (
            self._certificate(settings.state_dir).ensure(names, datetime.now(UTC))
            if settings.lan
            else None
        )
        known: list[HubAuthenticatorInterface] = [
            LocalTokenAuthenticator(token),
            DeviceAuthenticator(registry, clock=self._now),
        ]
        if agent is not None:
            # A host LLM's MCP server (ADR-0100): its own key, and only the scopes declared.
            known.append(AgentTokenAuthenticator(agent, settings.agent_scopes))
        # Last: an engine session's own token (SP-LOOPS Phase 6), found in the registry the
        # worker writes in this same state folder, and good for web search and fetch alone.
        known.append(
            SessionTokenAuthenticator(
                SessionTokenLookup(SessionRegistry(settings.state_dir)),
                clock=self._now,
                logger=StructlogAppLogger(owner="hub"),
            )
        )
        authenticator = FirstOf(known)
        async with self._open_app() as resources:
            await live.start()
            probes = CliHubProbes(
                resources=resources, settings=settings, store=store, lanes=scanner
            )
            service = HubService(
                projects=resources.projects,
                gates=resources.gates,
                gate_lookup=resources.gates,
                gate_answers=resources.gate_answers,
                budgets=resources.project_budgets,
                queue=resources.queue_priority,
                ledger=PostgresLedgerSearchRepository(resources.ledger._pool),
                ledger_range=resources.ledger,
                documents=CliHubDocuments(),
                probes=probes,
                lifecycle=CliProjectLifecycle(projects_root=settings.projects_root),
            )
            pairing = HubPairing(
                registry,
                self._pairing_ledger(resources.ledger._pool),
                clock=self._now,
                fingerprint=tls.fingerprint if tls is not None else "",
                address=(bound, listen),
            )
            app = self._factory.build(
                service,
                authenticator=authenticator,
                allowed_hosts=allowed,
                ready=probes.ready,
                live=live,
                pairing=pairing,
                workflows=self.workflows(os.environ),
                runs=runs,
                acp_sessions=self._acp_sessions(resources.ledger._pool, acp),
                web=self._web_tools(resources.ledger._pool, web, settings.state_dir),
                inputs=self._hub_inputs(resources),
            )
            scheme = "https" if tls is not None else "http"
            typer.echo(f"vibey hub on {scheme}://{self._shown(bound)}:{listen}/api/v1")
            typer.echo(f"host token: {settings.state_dir / 'token'} (owner-only)")
            if tls is not None:
                typer.echo(f"certificate fingerprint (sha256): {tls.fingerprint}")
            # Written only now that the socket listens: the port it names is this hub's.
            store.record_serving(
                ServingRecord(host=bound, port=listen, pid=os.getpid(), tls=tls is not None)
            )
            advert: AdvertisementInterface | None = None
            copies: list[socket.socket] = []
            try:
                # Inside the `try`: a registration that fails still clears the record.
                advert = await self._advertise(names, listen, tls)
                # Duplicates: uvicorn closes what it is handed before it waits for open
                # connections, for as long as they last, while this record still names the
                # port. The hub's own sockets keep it until the record is cleared
                # (review 1 M-2).
                for sock in sockets:
                    copies.append(sock.dup())
                await self._server.serve(app, sockets=copies, tls=tls)
            finally:
                store.clear_serving(os.getpid())
                for copy in copies:
                    copy.close()  # closed by uvicorn already; a second close does nothing
                if advert is not None:
                    await advert.close()
                await live.stop()

    async def _advertise(
        self, names: frozenset[str], port: int, tls: HubTls | None
    ) -> AdvertisementInterface | None:
        """`_vibey._tcp` on the LAN, or nothing: only a TLS hub on a declared LAN is
        announced, and one with no LAN address to announce says so and carries on."""
        if tls is None:
            return None
        addresses = self._advertiser.lan_addresses(names)
        if not addresses:
            typer.echo("mDNS: no LAN address to advertise; devices must be told the address")
            return None
        return await self._advertiser.advertise(
            instance=self._advertiser.instance(),
            server=self._advertiser.instance(),
            port=port,
            addresses=addresses,
            fingerprint=tls.fingerprint,
            api_version="1",
        )

    def exposure_line(self) -> bool:
        """`vibey doctor`'s `hub-exposure` line, printed; False only on FAIL."""
        lines, ok = self.exposure_lines()
        for line in lines:
            typer.echo(line)
        return ok

    def exposure_lines(self) -> tuple[list[str], bool]:
        """The `hub-exposure` line, returned rather than printed, and False only on FAIL. A
        `[hub]` table that cannot be read is a FAIL: no declaration can be judged against it.

        About your own hub: `[hub]` and its record come from your own `vibey.toml`, never the
        folder doctor runs in, whose planted record could otherwise claim a loopback-only hub
        while yours listens elsewhere (SP-ACP Task 11a)."""
        try:
            settings = self._settings.load(self._user_config())
        except ConfigError as exc:
            return [f"FAIL {'hub-exposure':<20} {exc}"], False
        finding = self._exposure.run(settings, LocalTokenStore(settings.state_dir))
        return [f"{finding.mark} {'hub-exposure':<20} {finding.detail}"], finding.ok

    @staticmethod
    def _person_inputs(resources: AppResources) -> HubInputsServiceInterface:
        """The run inputs over the hub's open app: the person's `[inputs]` limits and store,
        read on first use, as the worker reads them (ADR-0104, ADR-0105, ADR-0108)."""
        return HubInputsService(
            BootstrapSupport.run_inputs_service(resources, BootstrapSupport.run_inputs_limits)
        )

    @staticmethod
    def _shown(host: str) -> str:
        return f"[{host}]" if ":" in host else host

    @staticmethod
    async def _never_ready() -> bool:
        return False

    @staticmethod
    def workflows(environ: Mapping[str, str]) -> RemoteCommandServiceInterface | None:
        """The service the hub's `/workflows/runs` routes drive (ADR-0085), from the same
        `VIBEY_WORKFLOWS_*` settings `vibey -w` reads. Settings that are not valid leave the
        routes answering 503 and say why, rather than keeping the hub from serving."""
        from vibey.cli.engine.services.workflows_command import WorkflowsCommand

        try:
            return WorkflowsCommand.default_service(environ)
        except ValueError as invalid:
            typer.echo(f"workflows: off ({invalid})", err=True)
            return None

    @staticmethod
    async def _never_connect() -> None:
        raise RuntimeError("the OpenAPI-only app never listens")
