# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import typer

from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.bootstrap.engine.services.loop_client_composition import LoopClientComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.services.interfaces.loop_submit_command_interface import (
    LoopSubmitCommandInterface,
)
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.loop_membership import LoopMembership
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.engine.models.engine_invocation_not_configured import (
    EngineInvocationNotConfigured,
)
from vibey.infrastructure.engine.models.engine_invocation_settings import (
    EngineInvocationSettings,
)
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.config_loader import ConfigLoader

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.bootstrap.engine.services.interfaces.loop_client_composition_interface import (
        LoopClientCompositionInterface,
    )
    from vibey.domain.engine.models.run_progress import RunProgress
    from vibey.domain.engine.models.run_result import RunResult
    from vibey.domain.engine.models.vibey_config import VibeyConfig


class LoopSubmitCommand(LoopSubmitCommandInterface):
    """One run, pinned to one adapter, watched by the operator who sent it (ADR-0046 §3).
    It needs the bus and no database."""

    CALLER = "vibey loop submit"
    #: EX_TEMPFAIL: busy, try again (ADR-0046 §5).
    EXIT_SATURATED = 75
    #: EX_UNAVAILABLE: the loop cannot place this pin at all.
    EXIT_UNROUTABLE = 69

    def __init__(
        self,
        *,
        environ: Mapping[str, str] = os.environ,
        clock: ClockInterface | None = None,
        compose: Callable[..., LoopClientCompositionInterface] = LoopClientComposition,
        run_ids: Callable[[], UUID] = uuid4,
        project_dir: Callable[[], Path] = Path.cwd,
    ) -> None:
        self._environ = environ
        self._clock = SystemClock() if clock is None else clock
        self._compose = compose
        self._run_ids = run_ids
        self._project_dir = project_dir

    async def run(
        self,
        *,
        engine: str,
        prompt_file: Path,
        cwd: Path,
        model: str | None,
        timeout_seconds: int,
    ) -> int:
        try:
            engine_id = EngineId(engine)
            descriptor = ClaudeloopLocalDescriptors.by_engine_id()[engine_id]
        except (ValueError, KeyError):
            typer.echo(f"unknown engine {engine!r}", err=True)
            return 2
        settings = EngineInvocationSettings.from_sources(self._config(), self._environ)
        if settings.amqp_url is None:
            typer.echo(str(EngineInvocationNotConfigured()), err=True)
            return 2
        loop_id = LoopMembership().loop_of(descriptor)
        config = settings.loop_services.for_loop(loop_id)
        run_id = self._run_ids()
        now = self._clock.now()
        request = RunRequest(
            run_id=run_id,
            loop_id=loop_id,
            engine_id=engine_id.value,
            route_id=None,
            model_pin=model,
            purpose=RunPurpose.RUN,
            args=("run", str(prompt_file.resolve())),
            cwd=str(cwd.resolve()),
            run_dir=f"{descriptor.state_dir}/runs/{run_id}",
            supersedes=None,
            deadline_seconds=timeout_seconds,
            start_by=now + timedelta(seconds=config.run_queue_wait_seconds),
            capture_output=False,
            requested_at=now,
            caller=self.CALLER,
        )
        composition = self._compose(settings=settings, clock=self._clock)
        try:
            client = await composition.open()
            result = await client.submit_and_wait(
                request,
                accept_wait=timedelta(seconds=config.route_wait_seconds),
                run_wait=timedelta(seconds=timeout_seconds),
                on_progress=self._progress,
            )
        except EngineQueueSaturated as exc:
            typer.echo(str(exc), err=True)
            return self.EXIT_SATURATED
        except (AmqpError, ValueError) as exc:  # ValueError: a URL nothing can use
            typer.echo(f"the loop bus failed: {exc}", err=True)
            return 1
        finally:
            await composition.aclose()
        return self._report(result)

    def _config(self) -> VibeyConfig:
        path = self._project_dir() / "vibey.toml"
        if path.is_file():
            return ConfigLoader.load_config_from_path(path, self._environ)
        return ConfigLoader.load_config_from_environment(self._environ)

    @staticmethod
    def _progress(progress: RunProgress) -> None:
        typer.echo(progress.line)

    def _report(self, result: RunResult) -> int:
        if result.status is RunStatus.EXITED and result.exit_code is not None:
            return result.exit_code
        typer.echo(result.detail, err=True)
        return self.EXIT_UNROUTABLE if result.status is RunStatus.UNROUTABLE else 1
