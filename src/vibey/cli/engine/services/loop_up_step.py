# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey up`'s loop-service step (vibey#1029): service mode needs the loops to be served.

Nothing happens unless engines are invoked as a service. A loop that already has a router and
a seat consuming is left alone; otherwise `vibey loop-service --loop NAME` is started detached
and the step waits until it consumes, so "started" is something observed (sub-doctrine 12.e).
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

import typer

from vibey.bootstrap.engine.models.served_loops_plan import ServedLoopsPlan
from vibey.bootstrap.engine.services.interfaces.loop_client_composition_interface import (
    LoopClientCompositionInterface,
)
from vibey.bootstrap.engine.services.interfaces.served_loops_interface import ServedLoopsInterface
from vibey.bootstrap.engine.services.loop_client_composition import LoopClientComposition
from vibey.bootstrap.engine.services.served_loops import ServedLoops
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.services.interfaces.loop_up_step_interface import LoopUpStepInterface
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.services.seat_slug import SeatSlug
from vibey.infrastructure.engine.models.engine_invocation_settings import EngineInvocationSettings
from vibey.infrastructure.engine.services.interfaces.loop_readiness_interface import (
    LoopReadinessInterface,
)
from vibey.infrastructure.engine.services.interfaces.worker_launcher_interface import (
    WorkerLauncherInterface,
)


class LoopUpStep(LoopUpStepInterface):
    """Declared by `interfaces/loop_up_step_interface.py::LoopUpStepInterface`."""

    EXIT_FAILED: Final = 1

    POLL_SECONDS: Final = 0.25

    def __init__(
        self,
        *,
        launcher: WorkerLauncherInterface,
        log_dir: Callable[[], Path],
        served: ServedLoopsInterface | None = None,
        config_path: Callable[[], Path] = lambda: Path.cwd() / "vibey.toml",
        environ: Callable[[], Mapping[str, str]] = lambda: os.environ,
        bus: Callable[[EngineInvocationSettings], LoopClientCompositionInterface] = (
            lambda settings: LoopClientComposition(settings=settings, clock=SystemClock())
        ),
    ) -> None:
        self._launcher = launcher
        self._log_dir = log_dir
        self._served = served or ServedLoops()
        self._config_path = config_path
        self._environ = environ
        self._bus = bus

    def run(self, *, timeout: float, enabled: bool, dry_run: bool) -> None:
        plan = self._served.plan(self._config_path(), self._environ())
        if plan.config_error is not None:
            typer.echo(f"loop services: vibey.toml was not read: {plan.config_error}", err=True)
        if not plan.loops:
            return
        if not enabled:
            typer.echo("loop services: skipped (--no-loops)")
            return
        for engine in plan.unhosted:
            typer.echo(
                f"loop services: {engine} is enabled but is no paidloop seat; declare it in "
                "[loop_services.paidloop] models",
                err=True,
            )
        if not plan.settings.amqp_url:
            message = "loop services: engines are invoked as a service and no AMQP URL is set"
            if dry_run:
                typer.echo(message)
                return
            self._refuse(f"{message}: export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/")
        asyncio.run(self._serve(plan, timeout=timeout, dry_run=dry_run))

    async def _serve(self, plan: ServedLoopsPlan, *, timeout: float, dry_run: bool) -> None:
        bus = self._bus(plan.settings)
        try:
            try:
                readiness = await bus.readiness()
            except Exception as exc:  # noqa: BLE001 - any refusal to connect is the finding
                if dry_run:
                    typer.echo(f"loop services: the broker is not reachable ({exc})")
                    return
                self._refuse(f"loop services: the broker is not reachable: {exc}")
            for check in plan.loops:
                await self._loop(readiness, plan, check.loop_id, timeout=timeout, dry_run=dry_run)
        finally:
            await bus.aclose()

    async def _loop(
        self,
        readiness: LoopReadinessInterface,
        plan: ServedLoopsPlan,
        loop: Loop,
        *,
        timeout: float,
        dry_run: bool,
    ) -> None:
        if await self._unready(readiness, plan, loop) is None:
            typer.echo(f"{loop.value}: already served")
            return
        arguments = ["loop-service", "--loop", loop.value]
        log = self._log_dir() / f"loop-{loop.value}.log"
        if dry_run:
            typer.echo(f"would start: vibey {' '.join(arguments)} (log {log})")
            return
        pid = self._launcher.start(arguments, log=log)
        deadline = time.monotonic() + timeout
        while (reason := await self._unready(readiness, plan, loop)) is not None:
            if time.monotonic() >= deadline:
                self._refuse(
                    f"{loop.value}: started (pid {pid}) but not serving after {timeout:g}s: "
                    f"{reason}; log: {log}"
                )
            await asyncio.sleep(self.POLL_SECONDS)
        typer.echo(f"{loop.value} started (pid {pid}); log: {log}")

    @staticmethod
    async def _unready(
        readiness: LoopReadinessInterface, plan: ServedLoopsPlan, loop: Loop
    ) -> str | None:
        names = plan.settings.loop_services.for_loop(loop).effective_models(loop)
        # A sovereign seat is named for its model; a paid seat is its adapter's id.
        seats = (
            dict(SeatSlug().unique(names))
            if loop is Loop.SOVEREIGNLOOP
            else {name: name for name in names}
        )
        return await readiness.unready_reason(loop, seats, names[0])

    @staticmethod
    def _refuse(message: str) -> None:
        typer.echo(message, err=True)
        raise typer.Exit(LoopUpStep.EXIT_FAILED)
