# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.controllers.interfaces.app_support_interface import AppSupportInterface
from vibey.cli.codexloop.services.approval_cmd import ApprovalCmd
from vibey.cli.codexloop.services.capacity import Capacity
from vibey.cli.codexloop.services.codexloop_doctor import CodexloopDoctor
from vibey.cli.codexloop.services.codexloop_prompt import CodexloopPrompt
from vibey.cli.codexloop.services.codexloop_stop import CodexloopStop
from vibey.cli.codexloop.services.cwd_cmd_support import CwdCmdSupport
from vibey.cli.codexloop.services.effort_cmd_support import EffortCmdSupport
from vibey.cli.codexloop.services.logs_support import LogsSupport
from vibey.cli.codexloop.services.model_cmd_support import ModelCmdSupport
from vibey.cli.codexloop.services.reset_support import ResetSupport
from vibey.cli.codexloop.services.resume_support import ResumeSupport
from vibey.cli.codexloop.services.run_support import RunSupport
from vibey.cli.codexloop.services.runs_support import RunsSupport
from vibey.cli.codexloop.services.sandbox_cmd import SandboxCmd
from vibey.cli.codexloop.services.savepoints_support import SavepointsSupport
from vibey.cli.codexloop.services.snapshot_support import SnapshotSupport
from vibey.cli.codexloop.services.status_support import StatusSupport
from vibey.cli.codexloop.services.threads import Threads
from vibey.cli.codexloop.services.unwind_support import UnwindSupport
from vibey.cli.codexloop.services.watch_support import WatchSupport
from vibey.cli.codexloop.services.wind_down_cmd_support import WindDownCmdSupport
from vibey.domain.codexloop.services.codexloop_verbosity import CodexloopVerbosity
from vibey.domain.engine.models.vibey_version import VibeyVersion


class AppSupport(AppSupportInterface):
    """Typer root app and console-script entry point.

    Registered in pyproject.toml as:
        [project.scripts]
        codexloop = "vibey.cli.codexloop.controllers.app_support:main"
    """

    app = typer.Typer(
        name="codexloop",
        help=(
            "Onion-architected, autonomous OpenAI Codex session runner — never "
            "blocks on a human, distinguishes rate limits from exhausted credits, "
            "and resumes safely across usage windows."
        ),
        add_completion=False,
        no_args_is_help=True,
    )

    @staticmethod
    def _version_callback(value: bool) -> None:
        if value:
            typer.echo(f"codexloop {VibeyVersion.CURRENT}")
            raise typer.Exit()

    @staticmethod
    @app.callback()
    def main_callback(
        version: bool = typer.Option(
            False,
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show the installed codexloop version and exit.",
        ),
        verbose: int = typer.Option(
            0,
            "--verbose",
            "-v",
            count=True,
            help="More detail: -v debug, -vv also third-party libraries, -vvv full payloads.",
        ),
        quiet: bool = typer.Option(False, "--quiet", "-q", help="Warnings and errors only."),
        log_level: str | None = typer.Option(
            None, "--log-level", help="DEBUG, INFO, WARNING, ERROR or CRITICAL. Overrides -v."
        ),
        log_file: Path | None = typer.Option(
            None, "--log-file", help="Also write redacted JSON lines to this file."
        ),
    ) -> None:
        del version
        try:
            plan = CodexloopVerbosity.resolve_log_plan(
                verbose=verbose, quiet=quiet, log_level=log_level
            )
        except ValueError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(code=2) from exc
        Bootstrap.configure_cli_logging(plan=plan, log_file=log_file)

    app.command()(RunSupport.run)

    app.command()(ResumeSupport.resume)

    app.command()(Threads.threads)

    app.command()(StatusSupport.status)

    app.command()(LogsSupport.logs)

    app.command()(RunsSupport.runs)

    app.command()(CodexloopPrompt.prompt)

    app.command()(CodexloopStop.stop)

    app.command(name="wind-down")(WindDownCmdSupport.wind_down)

    app.command()(Capacity.capacity)

    app.command()(CodexloopDoctor.doctor)

    app.command()(WatchSupport.watch)

    app.command()(SavepointsSupport.savepoints)

    app.command()(UnwindSupport.unwind)

    app.command()(ResetSupport.reset)

    app.command()(SnapshotSupport.snapshot)

    app.command("model")(ModelCmdSupport.model_cmd)

    app.command("effort")(EffortCmdSupport.effort_cmd)

    app.command("approval")(ApprovalCmd.approval_cmd)

    app.command("sandbox")(SandboxCmd.sandbox_cmd)

    app.command("cwd")(CwdCmdSupport.cwd_cmd)

    app.add_typer(Bootstrap.build_api_typer_app(), name="api")

    @staticmethod
    def main() -> None:  # pragma: no cover — process entrypoint
        AppSupport.app()
