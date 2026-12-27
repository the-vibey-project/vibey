# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import asyncio
import os
import signal
import socket
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING

import typer

from vibey.bootstrap.engine.services.loop_service_composition import LoopServiceComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.services.interfaces.loop_service_command_interface import (
    LoopServiceCommandInterface,
)
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_instance_refused import LoopInstanceRefused
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.engine.models.loop_service_not_configured import (
    LoopServiceNotConfigured,
)
from vibey.infrastructure.engine.models.loop_service_role import LoopServiceRole
from vibey.infrastructure.engine.services.config_loader import ConfigLoader

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.bootstrap.engine.services.interfaces.loop_service_composition_interface import (
        LoopServiceCompositionInterface,
    )
    from vibey.domain.engine.models.vibey_config import VibeyConfig
    from vibey.infrastructure.engine.services.interfaces.loop_service_process_interface import (
        LoopServiceProcessInterface,
    )


class LoopServiceCommand(LoopServiceCommandInterface):
    """`vibey loop-service`: serve one loop until SIGTERM or SIGINT, then drain it
    (ADR-0046 §11). It needs the bus and no database."""

    #: EX_CONFIG: another instance already holds the queue (sub-doctrine 8.c).
    EXIT_SECOND_INSTANCE = 78
    DRAIN_SIGNALS = (signal.SIGTERM, signal.SIGINT)

    def __init__(
        self,
        *,
        environ: Mapping[str, str] = os.environ,
        clock: ClockInterface | None = None,
        compose: Callable[..., LoopServiceCompositionInterface] = LoopServiceComposition,
        project_dir: Callable[[], Path] = Path.cwd,
        instance: str | None = None,
    ) -> None:
        self._environ = environ
        self._clock = SystemClock() if clock is None else clock
        self._compose = compose
        self._project_dir = project_dir
        self._instance = instance or f"{socket.gethostname()}:{os.getpid()}"

    async def run(self, *, loop: str, role: str, seats: Sequence[str], capacity: int | None) -> int:
        try:
            loop_id = Loop(loop)
        except ValueError:
            typer.echo(f"loop must be 'sovereignloop' or 'paidloop', not {loop!r}", err=True)
            return 2
        try:
            service_role = LoopServiceRole(role)
        except ValueError:
            typer.echo(f"--role must be 'all', 'router', or 'seat', not {role!r}", err=True)
            return 2
        composition = self._compose(
            config=self._config(),
            environ=self._environ,
            clock=self._clock,
            instance=self._instance,
        )
        try:
            try:
                process = await composition.build(
                    loop_id=loop_id, role=service_role, seats=seats, capacity=capacity
                )
            except (ValueError, LoopServiceNotConfigured) as exc:
                typer.echo(str(exc), err=True)
                return 2
            await self._serve(process, composition.grace_seconds(loop_id))
        except LoopInstanceRefused as exc:
            typer.echo(str(exc), err=True)
            return self.EXIT_SECOND_INSTANCE
        except AmqpError as exc:
            typer.echo(f"the loop bus failed: {exc}", err=True)
            return 1
        finally:
            await composition.aclose()
        return 0

    def _config(self) -> VibeyConfig:
        path = self._project_dir() / "vibey.toml"
        if path.is_file():
            return ConfigLoader.load_config_from_path(path, self._environ)
        return ConfigLoader.load_config_from_environment(self._environ)

    async def _serve(self, process: LoopServiceProcessInterface, grace_seconds: float) -> None:
        stopping = asyncio.Event()
        events = asyncio.get_running_loop()
        # Before start, so a signal during a slow start still drains.
        for signum in self.DRAIN_SIGNALS:
            events.add_signal_handler(signum, stopping.set)
        try:
            await process.start()
            running = asyncio.create_task(process.run_forever())
            signalled = asyncio.create_task(stopping.wait())
            try:
                await asyncio.wait({running, signalled}, return_when=asyncio.FIRST_COMPLETED)
                await process.stop(grace_seconds=grace_seconds)
            finally:
                signalled.cancel()
                running.cancel()
                # A crash of run_forever is raised here; our own cancellation is not.
                with suppress(asyncio.CancelledError):
                    await running
        finally:
            for signum in self.DRAIN_SIGNALS:
                events.remove_signal_handler(signum)
