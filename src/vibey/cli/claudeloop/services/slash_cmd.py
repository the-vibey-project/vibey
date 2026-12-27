# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.slash_cmd_interface import SlashCmdInterface


class SlashCmd(SlashCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.slash_cmd`."""

    @staticmethod
    def slash_cmd(
        text: str = typer.Argument(..., help="Slash command text (must start with /)"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Inject a validated slash command into an active loop session."""
        if not text.startswith("/"):
            typer.echo("Slash command must start with '/'", err=True)
            raise typer.Exit(code=2)
        try:
            result = BootstrapOps.enqueue_slash(Path.cwd(), text, run_id=run_id)
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Enqueued slash for run {result.run_id}")
