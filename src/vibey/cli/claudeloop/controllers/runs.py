# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.runs_interface import RunsInterface


class Runs(RunsInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.runs`."""

    app = typer.Typer(help="List claudeloop run directories under .claudeloop/runs/")

    @staticmethod
    @app.callback(invoke_without_command=True)
    def runs() -> None:
        cwd = Path.cwd()
        rows = BootstrapOps.list_runs(cwd)
        if not rows:
            typer.echo("No runs found.")
            return
        for row in rows:
            typer.echo(
                f"{row['run_id']}  {row['status']:<10}  phase={row['phase']}  "
                f"attempt={row['attempt']}  pid={row['pid']}"
            )
