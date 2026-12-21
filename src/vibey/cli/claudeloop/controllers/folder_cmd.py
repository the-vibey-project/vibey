# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.folder_cmd_interface import FolderCmdInterface


class FolderCmd(FolderCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.folder_cmd`."""

    app = typer.Typer(help="Add or remove extra workspace folders for the active run")

    @staticmethod
    @app.command("add")
    def add(
        path: Path = typer.Argument(..., exists=True, file_okay=False, help="Folder to add"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="add",
                kind="folder",
                value=str(path.resolve()),
                run_id=run_id,
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued folder add for run {result.run_id}: {path}")

    @staticmethod
    @app.command("rm")
    def rm(
        path: Path = typer.Argument(..., help="Folder path to remove"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="rm",
                kind="folder",
                value=str(path),
                run_id=run_id,
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued folder rm for run {result.run_id}: {path}")
