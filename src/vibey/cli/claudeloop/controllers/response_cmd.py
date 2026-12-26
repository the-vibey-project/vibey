# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.response_cmd_interface import ResponseCmdInterface
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition


class ResponseCmd(ResponseCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.response_cmd`."""

    app = typer.Typer(help="Feedback and retry for the last assistant response")

    @staticmethod
    @app.command("copy")
    def copy(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        composition = ClaudeloopComposition.current(ctx)
        try:
            text = composition.copy_response(Path.cwd(), run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        if not text:
            typer.echo("No assistant response found.", err=True)
            raise typer.Exit(code=1)
        typer.echo(text)

    @staticmethod
    @app.command("good")
    def good(
        note: str = typer.Option("", "--note", help="Optional feedback note"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_response_feedback(
                Path.cwd(), "good", note=note, run_id=run_id
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued good feedback for run {result.run_id}")

    @staticmethod
    @app.command("bad")
    def bad(
        note: str = typer.Option("", "--note", help="Optional feedback note"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_response_feedback(
                Path.cwd(), "bad", note=note, run_id=run_id
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued bad feedback for run {result.run_id}")

    @staticmethod
    @app.command("retry")
    def retry(
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_response_retry(Path.cwd(), run_id=run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued response retry for run {result.run_id}")
