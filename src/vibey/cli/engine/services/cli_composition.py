# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import os
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from contextvars import ContextVar
from pathlib import Path
from typing import ClassVar, Self

import typer

from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.bootstrap.engine.services.interfaces.surface_composition_interface import (
    SurfaceCompositionInterface,
)
from vibey.bootstrap.engine.services.surface_composition import SurfaceComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.services.interfaces.cli_composition_interface import (
    CliCompositionInterface,
)
from vibey.infrastructure.engine.services.cloud_client_selector import CloudClientSelector
from vibey.infrastructure.engine.services.interfaces.cloud_client_selector_interface import (
    CloudClientSelectorInterface,
)
from vibey.infrastructure.engine.services.startup_config_resolver import StartupConfigResolver
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger


class CliComposition(CliCompositionInterface):
    """The CLI's declared seam: `runner.invoke(app, args, obj=CliComposition(...))`.

    The root callback binds that object for the invocation. A `ContextVar`, not click's
    current context: typer vendors its own click and publishes no way to ask it.
    """

    _bound: ClassVar[ContextVar[CliComposition | None]] = ContextVar(
        "vibey_cli_composition", default=None
    )

    def __init__(
        self,
        *,
        open_app: Callable[[], AbstractAsyncContextManager[AppResources]] | None = None,
        cloud_clients: CloudClientSelectorInterface | None = None,
        surface_composition: Callable[..., SurfaceCompositionInterface] = SurfaceComposition,
    ) -> None:
        self._surface_composition = surface_composition
        self._open_app = open_app
        self._cloud_clients = cloud_clients if cloud_clients is not None else CloudClientSelector()

    @property
    def cloud_clients(self) -> CloudClientSelectorInterface:
        return self._cloud_clients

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
