# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.connector_cmd_interface import (
    ConnectorCmdInterface,
)
from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition
from vibey.domain.claudeloop.models.capability_flag_conflict import CapabilityFlagConflict


class ConnectorCmd(ConnectorCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.connector_cmd`."""

    app = typer.Typer(help="Manage MCP connectors for the active run")

    @staticmethod
    @app.command("add")
    def add(
        name: str = typer.Argument(..., help="Connector name"),
        config: str = typer.Argument(..., help="JSON config or http(s) URL"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        value = config.strip()
        if value.startswith("{"):
            try:
                json.loads(value)
            except json.JSONDecodeError as exc:
                typer.echo(f"Invalid connector JSON: {exc}", err=True)
                raise typer.Exit(code=2) from exc
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="add",
                kind="connector",
                value=value,
                name=name,
                run_id=run_id,
            )
        except CapabilityFlagConflict as exc:
            # The usage error `run --connector` gives for the same clash (R12); nothing was queued.
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=2) from exc
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued connector add for run {result.run_id}: {name}")

    @staticmethod
    @app.command("rm")
    def rm(
        name: str = typer.Argument(..., help="Connector name"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="rm",
                kind="connector",
                value=name,
                name=name,
                run_id=run_id,
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued connector rm for run {result.run_id}: {name}")

    @staticmethod
    @app.command("list")
    def list_cmd(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        composition = ClaudeloopComposition.current(ctx)
        try:
            store = composition.get_resource_store(Path.cwd(), run_id)
            connectors = store.list_connectors()
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        if not connectors:
            typer.echo("No connectors.")
            return
        for key, cfg in sorted(connectors.items()):
            typer.echo(f"{key}: {json.dumps(cfg)}")
