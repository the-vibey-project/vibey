# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.cli.claudeloop.controllers.interfaces.savepoints_interface import SavepointsInterface
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition


class Savepoints(SavepointsInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.savepoints`."""

    app = typer.Typer(help="List git save points for a run")

    @staticmethod
    @app.callback(invoke_without_command=True)
    def savepoints(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        composition = ClaudeloopComposition.current(ctx)
        cwd = Path.cwd()
        try:
            points = composition.list_savepoints(cwd, run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        if not points:
            typer.echo("No save points.")
            return
        for point in points:
            typer.echo(
                f"#{point['n']}  {point['sha'][:12]}  {point['label']}  {point['at']}  {point['ref']}"
            )
