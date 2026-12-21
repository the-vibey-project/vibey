# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey serve`: the hub, the one HTTP surface `vibey mcp`, `vibey acp` and every other hub client reach (ADR-0067).

It listens on the loopback interface. Leaving it takes two things, both deliberate: an
explicit `--host <address>` on the command line, and `[hub] lan = true` in `vibey.toml`;
an address the file does not declare is refused (exit 2). A repository's file alone never
opens the LAN: without `--host` the hub binds loopback whatever the file says. Every route is
under `/api/v1`, answers only a `Host` it expects, and names its caller before it runs:
the host's own programs present the token in the hub's state directory (printed at
start); devices on the network pair (ADR-0067's pairing, a later change).

Everything it says comes from the services and presenters the CLI already uses -- the
documents are the ones `--json` prints -- so a client reads one contract whichever way
it asks (doctrine 7). `vibey serve --openapi` prints the OpenAPI 3.1 document and exits,
with no database; it is committed at `docs/reference/hub-api.json`.

This module is the composition for the hub: it is the one layer that may reach the CLI's
presenters, the TUI's dashboard read and the infrastructure together.
"""

import asyncio
import json
import os
import socket
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, cast
from uuid import UUID

import asyncpg
import typer

from vibey.application.engine.acp.acp_session_service import AcpSessionService
from vibey.application.engine.acp.interfaces.acp_session_repository_interface import (
    AcpSessionRepositoryInterface,
)
from vibey.application.engine.acp.interfaces.acp_session_service_interface import (
    AcpSessionServiceInterface,
)
from vibey.application.engine.dto import (
    GateAnswerOutcome,
    HumanGateRecord,
    ProjectBudget,
    ProjectRecord,
    QueueEntry,
)
from vibey.application.engine.hub.hub_inputs_service import HubInputsService
from vibey.application.engine.hub.hub_service import HubService
from vibey.application.engine.hub.interfaces.hub_inputs_service_interface import (
    HubInputsServiceInterface,
)
from vibey.application.engine.hub.interfaces.hub_service_interface import (
    HubDocument,
    HubServiceInterface,
)
from vibey.application.engine.hub.interfaces.web_tools_service_interface import (
    WebAuditPortInterface,
    WebFetchPortInterface,
    WebSearchPortInterface,
    WebToolsServiceInterface,
)
from vibey.application.engine.hub.web_tools_service import WebToolsService
from vibey.application.engine.interfaces.remote_command import RemoteCommandServiceInterface
from vibey.application.engine.interfaces.run_inputs_interface import RunInputsInterface
from vibey.application.engine.session_token_lookup import SessionTokenLookup
from vibey.bootstrap.engine.bootstrap import (
    AppResources,
    acp_user_config,
    build_app,
    database_url,
    run_inputs_limits,
    run_inputs_service,
)
from vibey.cli.engine.budget import BUDGET_PRESENTER
from vibey.cli.engine.errors import EXIT_USAGE
from vibey.cli.engine.gates import GATES_PRESENTER
from vibey.cli.engine.interfaces.budget_interface import BudgetPresenterInterface
from vibey.cli.engine.interfaces.gates_interface import GatesPresenterInterface
from vibey.cli.engine.interfaces.ledger_search_interface import LedgerSearchPresenterInterface
from vibey.cli.engine.interfaces.loops_interface import (
    LoopsCommandInterface,
    LoopsPresenterInterface,
)
from vibey.cli.engine.interfaces.projects_interface import ProjectsPresenterInterface
from vibey.cli.engine.interfaces.queue_interface import QueuePresenterInterface
from vibey.cli.engine.interfaces.serve_interface import ServeCommandInterface
from vibey.cli.engine.interfaces.status_interface import StatusPresenterInterface
from vibey.cli.engine.ledger_search import PRESENTER as LEDGER_PRESENTER
from vibey.cli.engine.loops import LOOPS, LOOPS_PRESENTER
from vibey.cli.engine.projects import PROJECTS_PRESENTER
from vibey.cli.engine.queue import QUEUE_PRESENTER
from vibey.cli.engine.status import STATUS_PRESENTER
from vibey.domain.engine.acp.settings import AcpSettings
from vibey.domain.engine.config import ConfigError
from vibey.domain.engine.hub_binding import HUB_BINDING, UndeclaredExposure
from vibey.domain.engine.hub_scope import HUB_SCOPES
from vibey.domain.engine.interfaces.hub_binding_interface import HubBindingPolicyInterface
from vibey.domain.engine.interfaces.ledger_query_interface import LedgerSearchResultInterface
from vibey.domain.engine.interfaces.queue_priority_interface import PriorityChangeInterface
from vibey.domain.engine.interfaces.run_ownership_interface import RunOwnershipInterface
from vibey.domain.engine.ledger import LedgerEvent
from vibey.domain.engine.run_ownership import RunOwnership
from vibey.domain.engine.web_tools import WebToolSettings
from vibey.infrastructure.engine.acp.acp_settings_loader import ACP_SETTINGS
from vibey.infrastructure.engine.acp.interfaces.acp_settings_loader_interface import (
    AcpSettingsLoaderInterface,
)
from vibey.infrastructure.engine.db.acp_session_repository import PostgresAcpSessionRepository
from vibey.infrastructure.engine.db.engine_health_repository import PostgresEngineHealthRepository
from vibey.infrastructure.engine.db.ledger_search_repository import PostgresLedgerSearchRepository
from vibey.infrastructure.engine.engines.descriptors import ALL_DESCRIPTORS
from vibey.infrastructure.engine.hub.authenticator import (
    AgentTokenAuthenticator,
    FirstOf,
    LocalTokenAuthenticator,
)
from vibey.infrastructure.engine.hub.devices import DeviceAuthenticator, DeviceRegistry
from vibey.infrastructure.engine.hub.exposure import HUB_EXPOSURE
from vibey.infrastructure.engine.hub.interfaces.app_interface import HubAppFactoryInterface
from vibey.infrastructure.engine.hub.interfaces.authenticator_interface import (
    HubAuthenticatorInterface,
)
from vibey.infrastructure.engine.hub.interfaces.devices_interface import DeviceRegistryInterface
from vibey.infrastructure.engine.hub.interfaces.exposure_interface import HubExposureCheckInterface
from vibey.infrastructure.engine.hub.interfaces.lanes_interface import LaneScannerInterface
from vibey.infrastructure.engine.hub.interfaces.live_interface import LedgerAnnouncementsInterface
from vibey.infrastructure.engine.hub.interfaces.mdns_interface import (
    AdvertisementInterface,
    MdnsAdvertiserInterface,
)
from vibey.infrastructure.engine.hub.interfaces.pairing_interface import (
    HubPairingInterface,
    PairingLedgerInterface,
)
from vibey.infrastructure.engine.hub.interfaces.serve_lock_interface import ServeLockInterface
from vibey.infrastructure.engine.hub.interfaces.server_interface import (
    HubServerInterface,
    LocalNamesInterface,
)
from vibey.infrastructure.engine.hub.interfaces.settings_interface import HubSettingsLoaderInterface
from vibey.infrastructure.engine.hub.interfaces.tls_interface import HubCertificateInterface
from vibey.infrastructure.engine.hub.lanes import LaneEngine, LaneScanner
from vibey.infrastructure.engine.hub.lifecycle import CliProjectLifecycle
from vibey.infrastructure.engine.hub.live import LedgerAnnouncements
from vibey.infrastructure.engine.hub.local_token import LocalTokenStore, ServingRecord
from vibey.infrastructure.engine.hub.mdns import MdnsAdvertiser
from vibey.infrastructure.engine.hub.pairing import HubPairing
from vibey.infrastructure.engine.hub.pairing_ledger import PostgresPairingLedger
from vibey.infrastructure.engine.hub.serve_lock import ServeLock
from vibey.infrastructure.engine.hub.server import HUB_SERVER, LOCAL_NAMES
from vibey.infrastructure.engine.hub.session_registry import SessionRegistry
from vibey.infrastructure.engine.hub.session_token_authenticator import SessionTokenAuthenticator
from vibey.infrastructure.engine.hub.settings import HUB_SETTINGS, HubSettings
from vibey.infrastructure.engine.hub.tls import HubCertificate, HubTls
from vibey.infrastructure.engine.hub.web_audit import PostgresWebAudit
from vibey.infrastructure.engine.logging import StructlogAppLogger
from vibey.infrastructure.engine.web.guarded_fetch import GuardedPageFetch
from vibey.infrastructure.engine.web.hub_search import HubWebSearch
from vibey.infrastructure.engine.web.interfaces.web_settings_loader_interface import (
    WebToolSettingsLoaderInterface,
)
from vibey.infrastructure.engine.web.web_settings_loader import WEB_SETTINGS
from vibey.tui.engine.dashboard import fetch_dashboard_state

if TYPE_CHECKING:
    from fastapi import FastAPI

DOCTOR_SCOPE: Final = "the checks the hub runs itself; `vibey doctor` on the host is the full check"
"""What the hub's doctor document says about its own reach (10.f)."""


class CliHubDocuments:
    """The hub's documents, from the presenters the CLI's `--json` prints through.

    Declared by `HubDocumentsInterface` (application/hub/interfaces)."""

    def __init__(
        self,
        *,
        projects: ProjectsPresenterInterface = PROJECTS_PRESENTER,
        gates: GatesPresenterInterface = GATES_PRESENTER,
        budget: BudgetPresenterInterface = BUDGET_PRESENTER,
        queue: QueuePresenterInterface = QUEUE_PRESENTER,
        ledger: LedgerSearchPresenterInterface = LEDGER_PRESENTER,
    ) -> None:
        self._projects = projects
        self._gates = gates
        self._budget = budget
        self._queue = queue
        self._ledger = ledger

    def projects(
        self, projects: Sequence[ProjectRecord], open_gates: Mapping[UUID, int]
    ) -> HubDocument:
        return json.loads(self._projects.projects_json(projects, open_gates))

    def gates(self, gates: Sequence[HumanGateRecord], names: Mapping[UUID, str]) -> HubDocument:
        return json.loads(self._gates.gates_json(gates, names))

    def answered(self, outcome: GateAnswerOutcome) -> HubDocument:
        record = outcome.record
        return {
            "gate_id": str(record.gate_id),
            "project_id": str(record.project_id),
            "kind": record.kind,
            "answer": dict(record.answer) if record.answer is not None else None,
            "answered_by": record.answered_by,
            "answered_at": record.answered_at.isoformat() if record.answered_at else None,
            "request_id": record.answer_request_id,
            "replayed": outcome.replayed,
        }

    def budget(self, budget: ProjectBudget) -> HubDocument:
        return self._budget.document(budget)

    def queue(self, project_id: UUID, entries: Sequence[QueueEntry]) -> HubDocument:
        return json.loads(self._queue.entries_json(project_id, entries))

    def bumped(self, change: PriorityChangeInterface) -> HubDocument:
        return json.loads(self._queue.change_json(change))

    def ledger(self, project_id: UUID, result: LedgerSearchResultInterface) -> HubDocument:
        return json.loads(self._ledger.machine(project_id, result))

    def events(self, project_id: UUID, events: Sequence[LedgerEvent]) -> HubDocument:
        return {
            "project_id": str(project_id),
            "events": [self._ledger.record(event) for event in events],
            "last_seq": events[-1].seq if events else None,
        }


class CliHubProbes:
    """The reads composed above the application layer: status through the TUI's
    dashboard read, loops through `vibey loops`, lanes and the hub's own checks.

    Declared by `HubProbesInterface` (application/hub/interfaces)."""

    def __init__(
        self,
        *,
        resources: AppResources,
        settings: HubSettings,
        store: LocalTokenStore,
        lanes: LaneScannerInterface,
        loops: LoopsCommandInterface = LOOPS,
        loops_presenter: LoopsPresenterInterface = LOOPS_PRESENTER,
        status: StatusPresenterInterface = STATUS_PRESENTER,
        exposure: HubExposureCheckInterface = HUB_EXPOSURE,
    ) -> None:
        self._resources = resources
        self._settings = settings
        self._store = store
        self._lanes = lanes
        self._loops = loops
        self._loops_presenter = loops_presenter
        self._status = status
        self._exposure = exposure

    async def status(self, project_id: UUID) -> HubDocument:
        resources = self._resources
        state = await fetch_dashboard_state(
            projects=resources.projects,
            jobs=resources.jobs,
            health=PostgresEngineHealthRepository(resources.ledger._pool),
            ledger=resources.ledger,
            project_id=project_id,
        )
        return self._status.document(state)

    def loops(self) -> HubDocument:
        return json.loads(self._loops_presenter.json(self._loops.report()))

    def lanes(self) -> HubDocument:
        return {"lanes": self._lanes.lanes()}

    def lane_tail(self, events_path: str, after: int) -> HubDocument:
        return self._lanes.tail(events_path, after)

    async def doctor(self) -> HubDocument:
        database = await self.ready()
        exposure = self._exposure.run(self._settings, self._store)
        return {
            "scope": DOCTOR_SCOPE,
            "checks": [
                {
                    "name": "database",
                    "mark": "PASS" if database else "FAIL",
                    "detail": "the database answers"
                    if database
                    else "the database does not answer",
                },
                {"name": "hub-exposure", "mark": exposure.mark, "detail": exposure.detail},
            ],
        }

    async def ready(self) -> bool:
        """True when the database answers a read."""
        try:
            await self._resources.projects.get_latest()
        except Exception:  # noqa: BLE001 - any failure to read is "not ready", said as such
            return False
        return True


class DeferredHubAppFactory:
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
        from vibey.infrastructure.engine.hub.app import HUB_APP

        return HUB_APP.build(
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


DEFERRED_HUB_APP: Final = DeferredHubAppFactory()


class ServeCommand:
    """Resolves where to listen, opens vibey, builds the hub, serves until stopped.

    Declared by `interfaces/serve_interface.py::ServeCommandInterface`."""

    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] = build_app,
        settings: HubSettingsLoaderInterface = HUB_SETTINGS,
        factory: HubAppFactoryInterface = DEFERRED_HUB_APP,
        binding: HubBindingPolicyInterface = HUB_BINDING,
        server: HubServerInterface = HUB_SERVER,
        names: LocalNamesInterface = LOCAL_NAMES,
        config_path: Callable[[], Path] = lambda: Path.cwd() / "vibey.toml",
        now: Callable[[], float] = time.time,
        announcements: Callable[[], LedgerAnnouncementsInterface] = (
            lambda: LedgerAnnouncements(lambda: asyncpg.connect(database_url()))
        ),
        exposure: HubExposureCheckInterface = HUB_EXPOSURE,
        devices: Callable[[Path], DeviceRegistryInterface] = DeviceRegistry,
        certificate: Callable[[Path], HubCertificateInterface] = HubCertificate,
        advertiser: MdnsAdvertiserInterface | None = None,
        pairing_ledger: Callable[[asyncpg.Pool], PairingLedgerInterface] = (PostgresPairingLedger),
        lock: Callable[[Path], ServeLockInterface] = ServeLock,
        acp_sessions: Callable[[asyncpg.Pool, AcpSettings], AcpSessionServiceInterface] = (
            lambda pool, acp: AcpSessionService(
                PostgresAcpSessionRepository(pool),
                HUB_SCOPES,
                sessions_max=acp.sessions_max,
                session_events_max=acp.session_events_max,
            )
        ),
        acp_settings: AcpSettingsLoaderInterface = ACP_SETTINGS,
        web_settings: WebToolSettingsLoaderInterface = WEB_SETTINGS,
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
        self._acp_settings = acp_settings
        self._web_settings = web_settings
        # Read when the hub starts, so a test may stand in for the person's own file.
        self._user_config = user_config or (lambda: acp_user_config())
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
            acp_sessions=AcpSessionService(cast(AcpSessionRepositoryInterface, None), HUB_SCOPES),
            web=WebToolsService(
                search=cast(WebSearchPortInterface, None),
                fetch=cast(WebFetchPortInterface, None),
                audit=cast(WebAuditPortInterface, None),
                settings=WebToolSettings(),
            ),
            inputs=HubInputsService(cast(RunInputsInterface, None)),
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
            raise typer.Exit(EXIT_USAGE) from exc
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
            engines=[LaneEngine(d.engine_id.value, d.state_dir) for d in ALL_DESCRIPTORS],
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
        return HubInputsService(run_inputs_service(resources, run_inputs_limits))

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
        from vibey.cli.engine.workflows import WorkflowsCommand

        try:
            return WorkflowsCommand.default_service(environ)
        except ValueError as invalid:
            typer.echo(f"workflows: off ({invalid})", err=True)
            return None

    @staticmethod
    async def _never_connect() -> None:
        raise RuntimeError("the OpenAPI-only app never listens")


SERVE: Final[ServeCommandInterface] = ServeCommand()
"""The command `vibey serve` runs. Annotated with the interface so `mypy --strict` checks
the class against its declared seam."""


def serve(
    host: Annotated[
        str | None,
        typer.Option(
            "--host",
            help="Address to listen on. Default loopback (127.0.0.1); any other address "
            "needs [hub] lan = true in vibey.toml.",
        ),
    ] = None,
    port: Annotated[
        int | None,
        typer.Option("--port", help="Port to listen on. Default [hub] port, else 8765."),
    ] = None,
    openapi: Annotated[
        bool,
        typer.Option("--openapi", help="Print the OpenAPI 3.1 document and exit; no database."),
    ] = False,
) -> None:
    """Serve the hub: the HTTP API `vibey mcp`, `vibey acp` and every other hub client reach, loopback by default."""
    # A module-level function because typer builds the command from a plain function's
    # signature. It holds no logic; the command class does.
    if openapi:
        typer.echo(SERVE.openapi(), nl=False)
        return
    asyncio.run(SERVE.run(host=host, port=port))
