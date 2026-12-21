# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.cwd_cmd_interface import CwdCmdInterface


class CwdCmd(CwdCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.cwd_cmd`."""

    @staticmethod
    def cwd_cmd(
        directory: Path = typer.Argument(
            ..., exists=True, file_okay=False, help="New working directory"
        ),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Queue a mid-run working-directory change at the next turn boundary."""
        try:
            result = BootstrapOps.enqueue_cwd(Path.cwd(), str(directory.resolve()), run_id=run_id)
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued set_cwd for run {result.run_id}: {directory}")
