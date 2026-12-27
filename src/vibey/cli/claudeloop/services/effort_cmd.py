# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.effort_cmd_interface import EffortCmdInterface


class EffortCmd(EffortCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.effort_cmd`."""

    @staticmethod
    def effort_cmd(
        effort: str = typer.Argument(..., help="Effort level: low|medium|high|xhigh|max"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Queue a mid-run effort change at the next turn boundary."""
        try:
            result = BootstrapOps.enqueue_effort(Path.cwd(), effort, run_id=run_id)
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued set_effort for run {result.run_id}: {effort}")
