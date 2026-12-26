# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test-harness execute`: the `local` backend's detached instance (sub-doctrine 8.e,
ADR-0045 sections 1, 3 and 11, issue #464). The requester spawns it; nobody types it.

Declared by `interfaces/harness_execute_command_interface.py`."""

from __future__ import annotations

import asyncio
import functools
import os
import signal
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Annotated

import typer

from vibey.bootstrap.engine.services.harness_composition import HarnessComposition
from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.cli.engine.services.interfaces.harness_execute_command_interface import (
    HarnessExecuteCommandInterface,
)
from vibey.cli.engine.services.interfaces.sigterm_latch_interface import SigtermLatchInterface
from vibey.cli.engine.services.sigterm_latch import SigtermLatch
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.services.config_loader import ConfigLoader


class HarnessExecuteCommand(HarnessExecuteCommandInterface):
    """Every collaborator is a seam."""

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
        echo: Callable[..., object] = typer.echo,
    ) -> None:
        self._factory = composition_factory
        self._latch = latch if latch is not None else SigtermLatch.sigterm_latch()
        self._load = config_loader
        self._echo = echo

    def run(self, *, request_file: Path, config: Path | None, environ: Mapping[str, str]) -> int:
        try:
            loaded = None if config is None else self._load(config, environ)
            composition = self._factory(loaded, environ, config_path=config)
            asyncio.run(self._execute(composition, request_file))
        except Exception as exc:  # noqa: BLE001 - a detached process says why it failed
            self._echo(f"vibey test-harness execute: {exc}", err=True)
            return 1
        return 0

    async def _execute(self, composition: HarnessCompositionInterface, request_file: Path) -> None:
        instance = composition.instance("local")
        loop = asyncio.get_running_loop()
        abandons: list[asyncio.Task[None]] = []

        def abandon() -> None:
            abandons.append(loop.create_task(instance.abandon_current()))

        # The real handlers go in first, then the latch is released: a SIGTERM is never dropped.
        for signum in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(signum, abandon)
        self._latch.release()
        if self._latch.fired:
            abandon()
        store = composition.store()
        result = await instance.handle(store.take_request(request_file))
        await asyncio.gather(*abandons)
        # The instance never stores an abandoned answer (so a redelivery runs again); the
        # requester here is waiting on the store, so it is told.
        if result.outcome is TestOutcome.ABANDONED:
            store.put_answer(result)

    @classmethod
    @functools.cache
    def shared(cls) -> HarnessExecuteCommand:
        return HarnessExecuteCommand()

    harness_app = typer.Typer(
        name="test-harness", help="The test harness's own processes.", no_args_is_help=True
    )

    @staticmethod
    @harness_app.callback()
    def group() -> None:
        """The test harness's own processes."""

    @staticmethod
    @harness_app.command("execute", hidden=True)
    def execute_cmd(
        ctx: typer.Context,
        request_file: Annotated[
            Path, typer.Option("--request-file", help="The stored request to run.")
        ],
        config: Annotated[
            Path | None, typer.Option("--config", help="The vibey.toml to read.")
        ] = None,
    ) -> None:
        """Run one stored test request; the local backend spawns this."""
        command = ctx.find_object(HarnessExecuteCommand) or HarnessExecuteCommand.shared()
        raise typer.Exit(command.run(request_file=request_file, config=config, environ=os.environ))
