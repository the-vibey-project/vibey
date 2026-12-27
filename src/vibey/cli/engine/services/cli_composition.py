# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import asyncio
import os
import urllib.request
from collections.abc import Awaitable, Callable, Iterator
from contextlib import AbstractAsyncContextManager, contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import ClassVar, Self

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
        local_http: UrlOpenerInterface = urllib.request.urlopen,
    ) -> None:
        self._local_http = local_http
        self._postgres_local = postgres_local
        self._locator = locator or ExecutableLocator()
        self._runner = runner or SyncCommandRunner()
        self._dashboard_app = dashboard_app
        self._replay_app = replay_app
        self._operator_runner = operator_runner
        self._sleep = sleep
        self._sigterm = sigterm or SigtermLatch.sigterm_latch()
        self._on_a_terminal = on_a_terminal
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
