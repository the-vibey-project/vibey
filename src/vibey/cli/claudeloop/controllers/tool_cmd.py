# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.controllers.interfaces.tool_cmd_interface import ToolCmdInterface


class ToolCmd(ToolCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.tool_cmd`."""

    app = typer.Typer(help="Approve or deny pending tool uses (manual permission mode)")

    @staticmethod
    @app.command("approve")
    def approve(
        request_id: str = typer.Argument(..., help="Pending tool request id"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Approve a pending tool use."""
        try:
            result = BootstrapOps.enqueue_tool_decision(
                Path.cwd(), request_id, allow=True, run_id=run_id
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Approved tool {request_id} for run {result.run_id}")

    @staticmethod
    @app.command("deny")
    def deny(
        request_id: str = typer.Argument(..., help="Pending tool request id"),
        reason: str = typer.Option("", "--reason", help="Denial reason shown to the agent"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Deny a pending tool use."""
        try:
            result = BootstrapOps.enqueue_tool_decision(
                Path.cwd(), request_id, allow=False, reason=reason, run_id=run_id
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Denied tool {request_id} for run {result.run_id}")
