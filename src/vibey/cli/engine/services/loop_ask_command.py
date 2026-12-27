# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections.abc import Callable, Mapping
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import typer

from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.bootstrap.engine.services.loop_client_composition import LoopClientComposition
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.services.interfaces.loop_ask_command_interface import (
    LoopAskCommandInterface,
)
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.seat_slug import SeatSlug
from vibey.infrastructure.bootstrap.models.amqp_error import AmqpError
from vibey.infrastructure.engine.models.engine_invocation_not_configured import (
    EngineInvocationNotConfigured,
)
from vibey.infrastructure.engine.models.engine_invocation_settings import (
    EngineInvocationSettings,
)
from vibey.infrastructure.engine.services.config_loader import ConfigLoader

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
    from vibey.bootstrap.engine.services.interfaces.loop_client_composition_interface import (
        LoopClientCompositionInterface,
    )
    from vibey.domain.engine.models.run_accepted import RunAccepted
    from vibey.domain.engine.models.run_result import RunResult
    from vibey.domain.engine.models.vibey_config import VibeyConfig


class LoopAskCommand(LoopAskCommandInterface):
    """One schema-constrained question, run on a sovereignloop seat as `gptossloop ask`
    (ADR-0046 §3). Nothing spawns the model directly; it needs the bus and no database.

    The seat runs in this command's own working folder under the loop's root, so the caller
    and the loop service share a filesystem."""

    CALLER = "vibey loop ask"
    ENGINE = EngineId.GPTOSSLOOP
    #: EX_TEMPFAIL: busy, try again (ADR-0046 §5).
    EXIT_SATURATED = 75
    #: EX_UNAVAILABLE: nothing on the loop can answer.
    EXIT_UNAVAILABLE = 69
    FILES = ("system.txt", "user.txt", "schema.json")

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

    async def check(self, *, model: str) -> int:
        settings = self._settings()
        if settings is None:
            return 2
        seats = {
            SeatSlug().of(name): name
            for name in settings.loop_services.sovereignloop.effective_models(Loop.SOVEREIGNLOOP)
        }
        composition = self._compose(settings=settings, clock=self._clock)
        try:
            readiness = await composition.readiness()
            reason = await readiness.unready_reason(Loop.SOVEREIGNLOOP, seats, model)
        except (AmqpError, ValueError) as exc:  # ValueError: a URL nothing can use
            typer.echo(f"the loop bus failed: {exc}", err=True)
            return 1
        finally:
            await composition.aclose()
        if reason is not None:
            typer.echo(reason, err=True)
            return self.EXIT_UNAVAILABLE
        return 0

    async def run(
        self,
        *,
        model: str,
        system_file: Path,
        user_file: Path,
        schema_file: Path,
        num_ctx: int,
        num_predict: int | None,
        think: str,
        timeout_seconds: int,
    ) -> int:
        settings = self._settings()
        if settings is None:
            return 2
        sources = (system_file, user_file, schema_file)
        missing = [str(path) for path in sources if not path.is_file()]
        if missing:
            typer.echo(f"no such file: {', '.join(missing)}", err=True)
            return 2
        root = settings.loop_services.root
        # The loop refuses a run outside its root; "/" allows the system temporary folder.
        with tempfile.TemporaryDirectory(
            prefix=".vibey-ask-", dir=None if root == "/" else root
        ) as folder:
            for source, name in zip(sources, self.FILES, strict=True):
                shutil.copyfile(source, Path(folder) / name)
            args = ["ask"]
            for flag, name in zip(
                ("--system-file", "--user-file", "--schema-file"), self.FILES, strict=True
            ):
                args += [flag, name]
            args += ["--num-ctx", str(num_ctx), "--timeout", str(timeout_seconds)]
            if num_predict is not None:
                args += ["--num-predict", str(num_predict)]
            if think:
                args += ["--think", think]
            return await self._submit(settings, model, tuple(args), Path(folder), timeout_seconds)

    async def _submit(
        self,
        settings: EngineInvocationSettings,
        model: str,
        args: tuple[str, ...],
        folder: Path,
        timeout_seconds: int,
    ) -> int:
        config = settings.loop_services.sovereignloop
        now = self._clock.now()
        request = RunRequest(
            run_id=self._run_ids(),
            loop_id=Loop.SOVEREIGNLOOP,
            engine_id=self.ENGINE.value,
            route_id=None,
            model_pin=model,
            purpose=RunPurpose.RUN,
            args=args,
            cwd=str(folder.resolve()),
            run_dir=None,
            supersedes=None,
            deadline_seconds=timeout_seconds,
            start_by=now + timedelta(seconds=config.run_queue_wait_seconds),
            capture_output=True,
            requested_at=now,
            caller=self.CALLER,
        )
        accepted: list[RunAccepted] = []
        composition = self._compose(settings=settings, clock=self._clock)
        try:
            client = await composition.open()
            result = await client.submit_and_wait(
                request,
                accept_wait=timedelta(seconds=min(config.route_wait_seconds, timeout_seconds)),
                run_wait=timedelta(seconds=timeout_seconds),
                on_accepted=accepted.append,
            )
        except EngineQueueSaturated as exc:
            typer.echo(str(exc), err=True)
            return self.EXIT_SATURATED
        except (AmqpError, ValueError) as exc:
            typer.echo(f"the loop bus failed: {exc}", err=True)
            return 1
        finally:
            await composition.aclose()
        return self._report(result, request, accepted)

    def _report(self, result: RunResult, request: RunRequest, accepted: list[RunAccepted]) -> int:
        if result.status is not RunStatus.EXITED or result.exit_code is None:
            typer.echo(result.detail, err=True)
            return self.EXIT_UNAVAILABLE if result.status is RunStatus.UNROUTABLE else 1
        if result.exit_code != 0:
            typer.echo((result.stderr or "").strip(), err=True)
            return result.exit_code
        try:
            response = json.loads(result.stdout or "")
        except ValueError:
            typer.echo("the runner's reply is not one JSON object", err=True)
            return 1
        answered_by = accepted[0] if accepted else None
        typer.echo(
            json.dumps(
                {
                    "response": response,
                    "loop_id": request.loop_id.value,
                    "engine_id": request.engine_id,
                    "seat": None if answered_by is None else answered_by.seat,
                    "model": request.model_pin,
                    "run_id": str(request.run_id),
                }
            )
        )
        return 0

    def _settings(self) -> EngineInvocationSettings | None:
        settings = EngineInvocationSettings.from_sources(self._config(), self._environ)
        if settings.amqp_url is None:
            typer.echo(str(EngineInvocationNotConfigured()), err=True)
            return None
        return settings

    def _config(self) -> VibeyConfig:
        path = self._project_dir() / "vibey.toml"
        if path.is_file():
            return ConfigLoader.load_config_from_path(path, self._environ)
        return ConfigLoader.load_config_from_environment(self._environ)
