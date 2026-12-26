# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.research_cmd_interface import ResearchCmdInterface
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition


class ResearchCmd(ResearchCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.research_cmd`."""

    app = typer.Typer(help="Deep research sessions for the active run")

    @staticmethod
    @app.command("start")
    def start(
        query: str = typer.Argument(..., help="Research query"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="add",
                kind="research",
                value=query,
                run_id=run_id,
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued research start for run {result.run_id}")

    @staticmethod
    @app.command("status")
    def status(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        composition = ClaudeloopComposition.current(ctx)
        try:
            rows = composition.research_status(Path.cwd(), run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        if not rows:
            typer.echo("No research sessions.")
            return
        for row in rows:
            typer.echo(json.dumps(row))
