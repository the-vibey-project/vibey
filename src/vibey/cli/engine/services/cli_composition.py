# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import asyncio
import os
import urllib.request
from collections.abc import Awaitable, Callable, Iterator
from contextlib import AbstractAsyncContextManager, contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Self

import typer

from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
    LocalStackFactoryInterface,
)
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.bootstrap.engine.services.interfaces.surface_composition_interface import (
    SurfaceCompositionInterface,
)
from vibey.bootstrap.engine.services.local_stack_composition import LocalStackComposition
from vibey.bootstrap.engine.services.surface_composition import SurfaceComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.services.interfaces.cli_composition_interface import (
    CliCompositionInterface,
)
from vibey.cli.engine.services.interfaces.runnable_app_interface import RunnableAppInterface
from vibey.cli.engine.services.interfaces.sigterm_latch_interface import SigtermLatchInterface
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.infrastructure.engine.services.cloud_client_selector import CloudClientSelector
from vibey.infrastructure.engine.services.executable_locator import ExecutableLocator
from vibey.infrastructure.engine.services.interfaces.cloud_client_selector_interface import (
    CloudClientSelectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
    ExecutableLocatorInterface,
)
from vibey.infrastructure.engine.services.interfaces.postgres_local_service_interface import (
    PostgresLocalServiceInterface,
)
from vibey.infrastructure.engine.services.interfaces.sync_command_runner_interface import (
    SyncCommandRunnerInterface,
)
from vibey.infrastructure.engine.services.interfaces.url_opener_interface import (
    UrlOpenerInterface,
)
from vibey.infrastructure.engine.services.postgres_local_service import PostgresLocalService
from vibey.infrastructure.engine.services.startup_config_resolver import StartupConfigResolver
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger
from vibey.infrastructure.engine.services.sync_command_runner import SyncCommandRunner

if TYPE_CHECKING:
    from vibey.application.engine.contracts.conformance_report import ConformanceReport
    from vibey.application.engine.services.interfaces.design_auto_accept_interface import (
        DesignAutoAcceptInterface,
    )
    from vibey.application.engine.services.interfaces.engine_adapter_interface import (
        EngineAdapterInterface,
    )
    from vibey.application.engine.services.interfaces.gate_auto_answer_sweep_interface import (
        GateAutoAnswerSweepInterface,
    )
    from vibey.cli.engine.services.interfaces.host_health_doctor_interface import (
        HostHealthDoctorInterface,
    )
    from vibey.cli.engine.services.interfaces.llm_tooling_section_interface import (
        LlmToolingSectionInterface,
    )
    from vibey.cli.engine.services.interfaces.local_database_doctor_interface import (
        LocalDatabaseDoctorInterface,
    )
    from vibey.cli.engine.services.interfaces.loop_bus_doctor_interface import (
        LoopBusDoctorInterface,
    )
    from vibey.cli.engine.services.interfaces.sabbath_command_interface import (
        SabbathCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.supervisor_command_interface import (
        SupervisorCommandInterface,
    )
    from vibey.cli.engine.services.interfaces.web_search_doctor_interface import (
        WebSearchDoctorInterface,
    )
    from vibey.domain.engine.models.log_plan import LogPlan
    from vibey.infrastructure.engine.services.interfaces.claude_loop_process_factory_interface import (
        ClaudeLoopProcessFactoryInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.cluster_preflight_interface import (
        ClusterPreflightInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
        DatabaseSecurityChecksInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.ollama_residency_interface import (
        OllamaResidencyInterface,
    )
    from vibey.infrastructure.engine.services.interfaces.worker_stopper_interface import (
        WorkerStopperInterface,
    )


class CliComposition(CliCompositionInterface):
    """The CLI's declared seam: `runner.invoke(app, args, obj=CliComposition(...))`.

    The root callback binds that object for the invocation. A `ContextVar`, not click's
    current context: typer vendors its own click and publishes no way to ask it.
    """

    _bound: ClassVar[ContextVar[CliComposition | None]] = ContextVar(
        "vibey_cli_composition", default=None
    )

    _local_stack_default: ClassVar[ContextVar[LocalStackFactoryInterface | None]] = ContextVar(
        "vibey_cli_default_local_stack", default=None
    )

    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] | None = None,
        cloud_clients: CloudClientSelectorInterface | None = None,
        local_stack: LocalStackFactoryInterface | None = None,
        surface_composition: Callable[..., SurfaceCompositionInterface] = SurfaceComposition,
        postgres_local: Callable[[], PostgresLocalServiceInterface] = PostgresLocalService,
        locator: ExecutableLocatorInterface | None = None,
        runner: SyncCommandRunnerInterface | None = None,
        dashboard_app: Callable[..., RunnableAppInterface] | None = None,
        replay_app: Callable[..., RunnableAppInterface] | None = None,
        operator_runner: Callable[..., None] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        sigterm: SigtermLatchInterface | None = None,
        on_a_terminal: Callable[[], bool] | None = None,
        engine_adapter: Callable[[EngineAdapterInterface], EngineAdapterInterface] | None = None,
        conformance: Callable[..., Awaitable[ConformanceReport]] | None = None,
        database_doctor: LocalDatabaseDoctorInterface | None = None,
        database_security: DatabaseSecurityChecksInterface | None = None,
        supervisor: SupervisorCommandInterface | None = None,
        host_health: HostHealthDoctorInterface | None = None,
        ollama_residency: OllamaResidencyInterface | None = None,
        claude_processes: ClaudeLoopProcessFactoryInterface | None = None,
        sabbath: SabbathCommandInterface | None = None,
        loop_bus: LoopBusDoctorInterface | None = None,
        gate_auto_answer_sweep: Callable[..., GateAutoAnswerSweepInterface] | None = None,
        design_auto_accept: Callable[..., DesignAutoAcceptInterface] | None = None,
        worker_stopper: Callable[[], WorkerStopperInterface] | None = None,
        log_plan: Callable[..., LogPlan] | None = None,
        llm_tooling: LlmToolingSectionInterface | None = None,
        web_search: WebSearchDoctorInterface | None = None,
        cluster_preflight: Callable[..., ClusterPreflightInterface] | None = None,
        cpu_count: Callable[[], int | None] = os.cpu_count,
        wire_follow: Callable[..., Iterator[Any]] | None = None,
        local_http: UrlOpenerInterface = urllib.request.urlopen,
    ) -> None:
        self._local_http = local_http
        self._wire_follow = wire_follow
        self._llm_tooling = llm_tooling
        self._web_search = web_search
        self._cluster_preflight = cluster_preflight
        self._cpu_count = cpu_count
        self._postgres_local = postgres_local
        self._locator = locator or ExecutableLocator()
        self._runner = runner or SyncCommandRunner()
        self._dashboard_app = dashboard_app
        self._replay_app = replay_app
        self._operator_runner = operator_runner
        self._sleep = sleep
        self._sigterm = sigterm or SigtermLatch.sigterm_latch()
        self._on_a_terminal = on_a_terminal
        self._engine_adapter = engine_adapter
        self._conformance = conformance
        self._database_doctor = database_doctor
        self._database_security = database_security
        self._supervisor = supervisor
        self._host_health = host_health
        self._ollama_residency = ollama_residency
        self._claude_processes = claude_processes
        self._sabbath = sabbath
        self._loop_bus = loop_bus
        self._gate_auto_answer_sweep = gate_auto_answer_sweep
        self._design_auto_accept = design_auto_accept
        self._worker_stopper = worker_stopper
        self._log_plan = log_plan
        self._local_stack = local_stack
        self._surface_composition = surface_composition
        self._open_app = open_app
        self._cloud_clients = cloud_clients if cloud_clients is not None else CloudClientSelector()

    @property
    def local_http(self) -> UrlOpenerInterface:
        return self._local_http

    @property
    def cloud_clients(self) -> CloudClientSelectorInterface:
        return self._cloud_clients

    @property
    def postgres_local(self) -> Callable[[], PostgresLocalServiceInterface]:
        return self._postgres_local

    @property
    def locator(self) -> ExecutableLocatorInterface:
        return self._locator

    @property
    def runner(self) -> SyncCommandRunnerInterface:
        return self._runner

    @property
    def dashboard_app(self) -> Callable[..., RunnableAppInterface]:
        if self._dashboard_app is not None:
            return self._dashboard_app
        # Imported here: the TUI toolkit loads only when a screen is asked for.
        from vibey.tui.engine.services.vibey_dashboard_app import VibeyDashboardApp

        return VibeyDashboardApp

    @property
    def replay_app(self) -> Callable[..., RunnableAppInterface]:
        if self._replay_app is not None:
            return self._replay_app
        from vibey.tui.engine.services.vibey_replay_app import VibeyReplayApp

        return VibeyReplayApp

    @property
    def operator_runner(self) -> Callable[..., None]:
        if self._operator_runner is not None:
            return self._operator_runner
        # kopf and the Kubernetes client are an optional extra: ImportError without them.
        from vibey.infrastructure.engine.controllers.handlers import Handlers

        return Handlers.run

    @property
    def sleep(self) -> Callable[[float], Awaitable[None]]:
        return self._sleep

    @property
    def sigterm(self) -> SigtermLatchInterface:
        return self._sigterm

    @property
    def on_a_terminal(self) -> Callable[[], bool] | None:
        return self._on_a_terminal

    @property
    def llm_tooling(self) -> LlmToolingSectionInterface | None:
        return self._llm_tooling

    @property
    def web_search(self) -> WebSearchDoctorInterface | None:
        return self._web_search

    @property
    def cluster_preflight(self) -> Callable[..., ClusterPreflightInterface] | None:
        return self._cluster_preflight

    @property
    def cpu_count(self) -> Callable[[], int | None]:
        return self._cpu_count

    @property
    def wire_follow(self) -> Callable[..., Iterator[Any]] | None:
        return self._wire_follow

    @property
    def engine_adapter(self) -> Callable[[EngineAdapterInterface], EngineAdapterInterface] | None:
        return self._engine_adapter

    @property
    def conformance(self) -> Callable[..., Awaitable[ConformanceReport]] | None:
        return self._conformance

    @property
    def database_doctor(self) -> LocalDatabaseDoctorInterface | None:
        return self._database_doctor

    @property
    def database_security(self) -> DatabaseSecurityChecksInterface | None:
        return self._database_security

    @property
    def supervisor(self) -> SupervisorCommandInterface | None:
        return self._supervisor

    @property
    def host_health(self) -> HostHealthDoctorInterface | None:
        return self._host_health

    @property
    def ollama_residency(self) -> OllamaResidencyInterface | None:
        return self._ollama_residency

    @property
    def claude_processes(self) -> ClaudeLoopProcessFactoryInterface | None:
        return self._claude_processes

    @property
    def sabbath(self) -> SabbathCommandInterface | None:
        return self._sabbath

    @property
    def loop_bus(self) -> LoopBusDoctorInterface | None:
        return self._loop_bus

    @property
    def gate_auto_answer_sweep(self) -> Callable[..., GateAutoAnswerSweepInterface] | None:
        return self._gate_auto_answer_sweep

    @property
    def design_auto_accept(self) -> Callable[..., DesignAutoAcceptInterface] | None:
        return self._design_auto_accept

    @property
    def worker_stopper(self) -> Callable[[], WorkerStopperInterface] | None:
        return self._worker_stopper

    @property
    def log_plan(self) -> Callable[..., LogPlan] | None:
        return self._log_plan

    @property
    def local_stack(self) -> LocalStackFactoryInterface:
        return self._local_stack or self._local_stack_default.get() or LocalStackComposition()

    @classmethod
    @contextmanager
    def default_local_stack(cls, factory: LocalStackFactoryInterface | None) -> Iterator[None]:
        """What a composition given no factory of its own uses, for as long as the block is
        open. None means this host's own."""
        token = cls._local_stack_default.set(factory)
        try:
            yield
        finally:
            cls._local_stack_default.reset(token)

    def open_app(self) -> AbstractAsyncContextManager[AppResources]:
        # Looked up here rather than bound at construction, so this is today's build_app.
        return (self._open_app or BootstrapSupport.build_app)()

    def open_reader(self) -> AbstractAsyncContextManager[AppResources]:
        """`open_app` for a command that only reads or writes the database: an unconfigured
        surface transport does not stop it, since it sends nothing (#7, ADR-0133)."""
        if self._open_app is not None:
            return self._open_app()
        return BootstrapSupport.build_app(surfaces_required=False)

    def compose_surfaces(self) -> SurfaceCompositionInterface:
        # Resolved as `build_app` resolves it: ./vibey.toml, else the environment.
        return self._surface_composition(
            config=StartupConfigResolver().resolve(Path.cwd()),
            environ=os.environ,
            clock=SystemClock(),
            logger=StructlogAppLogger(component="surfaces"),
        )

    @classmethod
    def bind(cls, ctx: typer.Context) -> None:
        given = ctx.find_object(CliComposition)
        if given is not None:
            token = cls._bound.set(given)
            ctx.call_on_close(lambda: cls._bound.reset(token))

    @classmethod
    def current(cls) -> Self:
        bound = cls._bound.get()
        return bound if isinstance(bound, cls) else cls()

    @classmethod
    def composed(cls) -> AbstractAsyncContextManager[AppResources]:
        return cls.current().open_app()

    @classmethod
    def reading(cls) -> AbstractAsyncContextManager[AppResources]:
        return cls.current().open_reader()
