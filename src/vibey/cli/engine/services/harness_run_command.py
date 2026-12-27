# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""`vibey test run`: the requester's command for the one test harness (sub-doctrine 8.e).

Declared by `interfaces/harness_run_command_interface.py`."""

from __future__ import annotations

import asyncio
import functools
import os
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Annotated

import typer

from vibey.bootstrap.engine.services.harness_composition import HarnessComposition
from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.harness_run_report import HarnessRunReport
from vibey.cli.engine.services.interfaces.harness_run_command_interface import (
    HarnessRunCommandInterface,
)
from vibey.cli.engine.services.interfaces.harness_run_report_interface import (
    HarnessRunReportInterface,
)
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)
from vibey.infrastructure.engine.services.config_loader import ConfigLoader


class HarnessRunCommand(HarnessRunCommandInterface):
    """Every collaborator is a seam; the environment is read, never written."""

    def __init__(
        self,
        *,
        composition_factory: Callable[..., HarnessCompositionInterface] = (
            HarnessComposition.from_sources
        ),
        report: HarnessRunReportInterface | None = None,
        config_loader: Callable[
            [Path, Mapping[str, str]], VibeyConfig
        ] = ConfigLoader.load_config_from_path,
        environ: Mapping[str, str] = os.environ,
        default_config: Path = Path("vibey.toml"),
        echo: Callable[..., object] = typer.echo,
    ) -> None:
        self._factory = composition_factory
        self._report = report if report is not None else HarnessRunReport()
        self._load = config_loader
        self._environ = environ
        self._default_config = default_config
        self._echo = echo

    def run(
        self,
        *,
        args: Sequence[str],
        gates: Sequence[str],
        fresh: bool,
        backend: str | None,
        wait_seconds: int | None,
        cwd: Path | None,
        config: Path | None,
        full_output: bool,
    ) -> int:
        environ = dict(self._environ)
        if backend is not None:
            environ["VIBEY_HARNESS_BACKEND"] = backend
        if wait_seconds is not None:
            environ["VIBEY_HARNESS_WAIT_SECONDS"] = str(wait_seconds)
        fresh = fresh or environ.get("VIBEY_HARNESS_FRESH") == "1"
        path = config or (self._default_config if self._default_config.exists() else None)
        try:
            floors = tuple(CoverageGate.parse(gate) for gate in gates)
            loaded = None if path is None else self._load(path, environ)
            composition = self._factory(loaded, environ, config_path=path)
            result = asyncio.run(
                self._request(composition, args, floors, fresh, (cwd or Path.cwd()), environ)
            )
        except (ValueError, OSError, TestHarnessNotConfigured) as exc:
            self._echo(f"vibey test run: {exc}", err=True)
            return Errors.EXIT_USAGE
        self._echo(
            self._report.render(
                result,
                announcement=composition.announcement,
                full_log=self._log(result) if full_output else None,
            )
        )
        return self._report.exit_code(result)

    async def _request(
        self,
        composition: HarnessCompositionInterface,
        args: Sequence[str],
        gates: tuple[CoverageGate, ...],
        fresh: bool,
        cwd: Path,
        environ: Mapping[str, str],
    ) -> TestRunResult:
        try:
            client = await composition.client()
            answered: TestRunResult = await client.request(
                cwd=cwd.resolve(),
                argv=tuple(args),
                gates=gates,
                fresh=fresh,
                grant=False,
                environ=environ,
            )
            return answered
        finally:
            await composition.aclose()

    def _log(self, result: TestRunResult) -> str | None:
        if result.log_path is None or not Path(result.log_path).is_file():
            return None
        return Path(result.log_path).read_text(errors="replace")

    @classmethod
    @functools.cache
    def shared(cls) -> HarnessRunCommand:
        return HarnessRunCommand()

    test_app = typer.Typer(
        name="test",
        help="Run tests through the one test harness: one run per machine at a time.",
        no_args_is_help=True,
    )

    @staticmethod
    @test_app.callback()
    def group() -> None:
        """Run tests through the one test harness: one run per machine at a time."""

    @staticmethod
    @test_app.command(
        "run", context_settings={"allow_extra_args": True, "ignore_unknown_options": True}
    )
    def run_cmd(
        ctx: typer.Context,
        pytest_args: Annotated[
            list[str] | None,
            typer.Argument(metavar="-- PYTEST_ARGS", help="What to pass to pytest."),
        ] = None,
        gate: Annotated[
            list[str] | None,
            typer.Option("--gate", help="A coverage floor, INCLUDE=MIN. Repeatable."),
        ] = None,
        fresh: Annotated[
            bool, typer.Option("--fresh", help="Run again even if a result is on record.")
        ] = False,
        backend: Annotated[
            str | None, typer.Option("--backend", help="auto, local or rabbitmq.")
        ] = None,
        wait_seconds: Annotated[
            int | None, typer.Option("--wait-seconds", help="How long to wait for the run.")
        ] = None,
        cwd: Annotated[Path | None, typer.Option("--cwd", help="The directory to test.")] = None,
        config: Annotated[
            Path | None, typer.Option("--config", help="The vibey.toml to read.")
        ] = None,
        full_output: Annotated[
            bool, typer.Option("--full-output", help="Print the whole log, not its tail.")
        ] = False,
    ) -> None:
        """Run the tests, or answer from a run of the same tree already on record."""
        command = ctx.find_object(HarnessRunCommand) or HarnessRunCommand.shared()
        with Errors.guard():
            code = command.run(
                args=pytest_args or (),
                gates=gate or (),
                fresh=fresh,
                backend=backend,
                wait_seconds=wait_seconds,
                cwd=cwd,
                config=config,
                full_output=full_output,
            )
        raise typer.Exit(code)
