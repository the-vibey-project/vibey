# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test-harness serve`: the machine's harness service, drained on SIGTERM (sub-doctrine
8.e, ADR-0045 section 1, issue #742).

Declared by `interfaces/harness_serve_command_interface.py`."""

from __future__ import annotations

import asyncio
import functools
import os
import signal
from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Annotated

import typer

from vibey.bootstrap.engine.services.harness_composition import HarnessComposition
from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.harness_execute_command import HarnessExecuteCommand
from vibey.cli.engine.services.interfaces.harness_serve_command_interface import (
    HarnessServeCommandInterface,
)
from vibey.cli.engine.services.interfaces.sigterm_latch_interface import SigtermLatchInterface
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)
from vibey.infrastructure.engine.services.config_loader import ConfigLoader


class HarnessServeCommand(HarnessServeCommandInterface):
    """Every collaborator is a seam; `after_start` is one for tests and embedders, and
    production passes nothing."""

    harness_app = HarnessExecuteCommand.harness_app

    def __init__(
        self,
        *,
        composition_factory: Callable[..., HarnessCompositionInterface] = (
            HarnessComposition.from_sources
        ),
        latch: SigtermLatchInterface | None = None,
        config_loader: Callable[
            [Path, Mapping[str, str]], VibeyConfig
        ] = ConfigLoader.load_config_from_path,
        after_start: Callable[[HarnessCompositionInterface], Awaitable[None]] | None = None,
        default_config: Path = Path("vibey.toml"),
        echo: Callable[..., object] = typer.echo,
    ) -> None:
        self._factory = composition_factory
        self._latch = latch if latch is not None else SigtermLatch.sigterm_latch()
        self._load = config_loader
        self._after_start = after_start
        self._default_config = default_config
        self._echo = echo
        self._stopping: asyncio.Event | None = None

    def request_stop(self) -> None:
        if self._stopping is not None:
            self._stopping.set()

    def run(self, *, config: Path | None, environ: Mapping[str, str]) -> int:
        path = config or (self._default_config if self._default_config.exists() else None)
        try:
            loaded = None if path is None else self._load(path, environ)
            composition = self._factory(loaded, environ, config_path=path)
        except (ValueError, OSError) as exc:
            return self._refuse(exc)
        return asyncio.run(self._serve(composition))

    def _refuse(self, reason: Exception) -> int:
        self._echo(f"vibey test-harness serve: {reason}", err=True)
        return Errors.EXIT_USAGE

    async def _serve(self, composition: HarnessCompositionInterface) -> int:
        self._stopping = asyncio.Event()
        try:
            try:
                service = composition.service()
            except TestHarnessNotConfigured as exc:
                return self._refuse(exc)
            await service.start()
            settings = composition.settings
            self._echo(
                f"test-harness started: instance={settings.instance} "
                f"queue={composition.names().request_queue()} state_dir={settings.state_dir}"
            )
            # The real handlers go in first, then the latch is released: none is dropped.
            loop = asyncio.get_running_loop()
            for signum in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(signum, self.request_stop)
            self._latch.release()
            if self._latch.fired:
                self.request_stop()
            if self._after_start is not None:
                await self._after_start(composition)
            await self._stopping.wait()
            await service.stop(grace_seconds=settings.run_bound_seconds)
            return 0
        finally:
            await composition.aclose()

    @classmethod
    @functools.cache
    def shared(cls) -> HarnessServeCommand:
        return HarnessServeCommand()

    @staticmethod
    @harness_app.command("serve")
    def serve_cmd(
        ctx: typer.Context,
        config: Annotated[
            Path | None, typer.Option("--config", help="The vibey.toml to read.")
        ] = None,
    ) -> None:
        """Run the machine's harness service until SIGTERM; needs a broker URL."""
        command = ctx.find_object(HarnessServeCommand) or HarnessServeCommand.shared()
        raise typer.Exit(command.run(config=config, environ=os.environ))
