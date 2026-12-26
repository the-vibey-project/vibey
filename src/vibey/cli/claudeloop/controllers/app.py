# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import typer

from vibey.bootstrap.claudeloop.services.runner_context import RunnerContext
from vibey.cli.claudeloop.controllers.artifact_cmd import ArtifactCmd
from vibey.cli.claudeloop.controllers.chat_cmd import ChatCmd
from vibey.cli.claudeloop.controllers.connector_cmd import ConnectorCmd
from vibey.cli.claudeloop.controllers.doctor_support import DoctorSupport
from vibey.cli.claudeloop.controllers.folder_cmd import FolderCmd
from vibey.cli.claudeloop.controllers.github_cmd import GithubCmd
from vibey.cli.claudeloop.controllers.interfaces.app_interface import AppInterface
from vibey.cli.claudeloop.controllers.memory_cmd import MemoryCmd
from vibey.cli.claudeloop.controllers.plugin_cmd import PluginCmd
from vibey.cli.claudeloop.controllers.research_cmd import ResearchCmd
from vibey.cli.claudeloop.controllers.response_cmd import ResponseCmd
from vibey.cli.claudeloop.controllers.runs import Runs
from vibey.cli.claudeloop.controllers.savepoints import Savepoints
from vibey.cli.claudeloop.controllers.sessions import Sessions
from vibey.cli.claudeloop.controllers.skill_cmd import SkillCmd
from vibey.cli.claudeloop.controllers.tool_cmd import ToolCmd
from vibey.cli.claudeloop.controllers.voice_cmd import VoiceCmd
from vibey.cli.claudeloop.services.attach_cmd import AttachCmd
from vibey.cli.claudeloop.services.cwd_cmd import CwdCmd
from vibey.cli.claudeloop.services.effort_cmd import EffortCmd
from vibey.cli.claudeloop.services.logs import Logs
from vibey.cli.claudeloop.services.man_page import ManPage
from vibey.cli.claudeloop.services.model_cmd import ModelCmd
from vibey.cli.claudeloop.services.permission_mode_support import PermissionModeSupport
from vibey.cli.claudeloop.services.preset_cmd import PresetCmd
from vibey.cli.claudeloop.services.prompt_support import PromptSupport
from vibey.cli.claudeloop.services.reset import Reset
from vibey.cli.claudeloop.services.resume import Resume
from vibey.cli.claudeloop.services.run import Run
from vibey.cli.claudeloop.services.slash_cmd import SlashCmd
from vibey.cli.claudeloop.services.snapshot_cmd import SnapshotCmd
from vibey.cli.claudeloop.services.status import Status
from vibey.cli.claudeloop.services.stop_support import StopSupport
from vibey.cli.claudeloop.services.unwind import Unwind
from vibey.cli.claudeloop.services.watch import Watch
from vibey.cli.claudeloop.services.web_search_cmd import WebSearchCmd
from vibey.cli.claudeloop.services.wind_down_cmd import WindDownCmd
from vibey.domain.claudeloop.services.verbosity_support import VerbositySupport
from vibey.domain.engine.models.vibey_version import VibeyVersion


class App(AppInterface):
    """The Typer root app and console-script entry point.

    Registered in pyproject.toml as:
        [project.scripts]
        claudeloop = "vibey.cli.claudeloop.controllers.app:main"
    """

    @staticmethod
    def _root_wants_man_help(argv: list[str]) -> bool:
        """True for ``claudeloop --help`` / ``-h`` / ``--man`` with no subcommand."""
        return len(argv) == 2 and argv[1] in ("--help", "-h", "--man")

    app = typer.Typer(
        name="claudeloop",
        help=(
            "Onion-architected, autonomous Claude Code session runner — never "
            "blocks on a human, distinguishes rate limits from exhausted credits, "
            "and resumes safely across usage windows."
        ),
        add_completion=False,
        no_args_is_help=True,
    )

    app.command(name="run")(Run.run)

    app.command(name="resume")(Resume.resume)

    app.command(name="stop")(StopSupport.stop)

    app.command(name="wind-down")(WindDownCmd.wind_down)

    app.command(name="prompt")(PromptSupport.prompt)

    app.command(name="model")(ModelCmd.model_cmd)

    app.command(name="effort")(EffortCmd.effort_cmd)

    app.command(name="preset")(PresetCmd.preset_cmd)

    app.command(name="permission-mode")(PermissionModeSupport.permission_mode)

    app.command(name="cwd")(CwdCmd.cwd_cmd)

    app.command(name="slash")(SlashCmd.slash_cmd)

    app.add_typer(ToolCmd.app, name="tool")

    app.command(name="attach")(AttachCmd.attach)

    app.command(name="unattach")(AttachCmd.unattach)

    app.add_typer(FolderCmd.app, name="folder")

    app.add_typer(SkillCmd.app, name="skill")

    app.add_typer(PluginCmd.app, name="plugin")

    app.add_typer(ConnectorCmd.app, name="connector")

    app.add_typer(GithubCmd.app, name="github")

    app.add_typer(ResearchCmd.app, name="research")

    app.command(name="web-search")(WebSearchCmd.web_search_cmd)

    app.add_typer(MemoryCmd.app, name="memory")

    app.add_typer(ArtifactCmd.app, name="artifact")

    app.add_typer(ChatCmd.app, name="chat")

    app.add_typer(ResponseCmd.app, name="response")

    app.add_typer(VoiceCmd.app, name="voice")

    app.command(name="speak")(VoiceCmd.speak)

    app.command(name="logs")(Logs.logs)

    app.command(name="status")(Status.status)

    app.command(name="snapshot")(SnapshotCmd.snapshot)

    app.command(name="unwind")(Unwind.unwind)

    app.command(name="reset")(Reset.reset)

    app.command(name="watch")(Watch.watch)

    app.add_typer(Runs.app, name="runs")

    app.add_typer(Savepoints.app, name="savepoints")

    app.add_typer(Sessions.app, name="sessions")

    app.add_typer(DoctorSupport.app, name="doctor")

    @staticmethod
    @app.command(
        "api",
        help="Generated 1:1 Anthropic SDK REST surface — run `claudeloop api <resource> ...`.",
        add_help_option=False,
    )
    def api_stub() -> None:
        """Show the generated API command tree."""
        RunnerContext.build_api_click_group()(["--help"])

    @staticmethod
    def _version_callback(value: bool) -> None:
        if value:
            typer.echo(f"claudeloop {VibeyVersion.CURRENT}")
            raise typer.Exit()

    @staticmethod
    @app.callback()
    def main_callback(
        version: bool = typer.Option(
            False,
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show the installed claudeloop version and exit.",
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
        del version  # handled entirely by the eager callback above
        try:
            plan = VerbositySupport.resolve_log_plan(
                verbose=verbose, quiet=quiet, log_level=log_level
            )
        except ValueError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(code=2) from exc
        RunnerContext.configure_cli_logging(plan=plan, log_file=log_file)

    @staticmethod
    def main(
        argv: list[str] | None = None,
        *,
        api_group: Callable[[], Any] | None = None,
        run: Callable[..., object] | None = None,
    ) -> int:
        """Run the command line over `argv`, or the process's own arguments."""
        import sys

        import click

        line = sys.argv if argv is None else argv
        if App._root_wants_man_help(line):
            ManPage.write_man_page()
            return 0

        if len(line) > 1 and line[1] == "api":
            group = (api_group or RunnerContext.build_api_click_group)()
            try:
                group.main(args=line[2:], prog_name="claudeloop api", standalone_mode=True)
            except click.exceptions.Exit as exc:
                code = 0 if exc.exit_code is None else exc.exit_code
                raise SystemExit(code) from exc
            return 0
        (run or App.app)(args=None if argv is None else argv[1:], prog_name="claudeloop")
        return 0
