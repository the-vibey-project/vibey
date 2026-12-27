# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.artifact_cmd_interface import ArtifactCmdInterface


class ArtifactCmd(ArtifactCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.artifact_cmd`."""

    app = typer.Typer(help="Run-scoped artifact files")

    @staticmethod
    @app.command("list")
    def list_cmd(
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            names = BootstrapOps.artifact_list(Path.cwd(), run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        if not names:
            typer.echo("No artifacts.")
            return
        for name in names:
            typer.echo(name)

    @staticmethod
    @app.command("get")
    def get(
        name: str = typer.Argument(..., help="Artifact name"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            path = BootstrapOps.artifact_get(Path.cwd(), name, run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(path.read_text(encoding="utf-8"))

    @staticmethod
    @app.command("put")
    def put(
        name: str = typer.Argument(..., help="Artifact name"),
        source: Path = typer.Argument(..., exists=True, help="Source file"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            dest = BootstrapOps.artifact_put(Path.cwd(), name, source, run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Stored artifact {name} → {dest}")

    @staticmethod
    @app.command("rm")
    def rm(
        name: str = typer.Argument(..., help="Artifact name"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            BootstrapOps.artifact_rm(Path.cwd(), name, run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Removed artifact {name}")
