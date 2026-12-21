# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.memory_cmd_interface import MemoryCmdInterface


class MemoryCmd(MemoryCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.memory_cmd`."""

    app = typer.Typer(help="Run-scoped memory notes")

    @staticmethod
    @app.command("list")
    def list_cmd(
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            items = BootstrapOps.memory_list(Path.cwd(), run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        if not items:
            typer.echo("No memories.")
            return
        for item in items:
            typer.echo(item.get("name", ""))

    @staticmethod
    @app.command("get")
    def get(
        name: str = typer.Argument(..., help="Memory name"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            body = BootstrapOps.memory_get(Path.cwd(), name, run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(body)

    @staticmethod
    @app.command("set")
    def set_cmd(
        name: str = typer.Argument(..., help="Memory name"),
        body: str = typer.Argument(..., help="Memory body text"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            path = BootstrapOps.memory_set(Path.cwd(), name, body, run_id)
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Wrote memory {name} → {path}")

    @staticmethod
    @app.command("rm")
    def rm(
        name: str = typer.Argument(..., help="Memory name"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            BootstrapOps.memory_rm(Path.cwd(), name, run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Removed memory {name}")
