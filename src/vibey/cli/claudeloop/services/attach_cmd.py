# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.attach_cmd_interface import AttachCmdInterface


class AttachCmd(AttachCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.attach_cmd`."""

    @staticmethod
    def attach(
        path: Path = typer.Argument(..., exists=True, help="File or directory to attach"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Attach a file or directory to the active run."""
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="add",
                kind="attachment",
                value=str(path.resolve()),
                run_id=run_id,
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued attach for run {result.run_id}: {path}")

    @staticmethod
    def unattach(
        name: str = typer.Argument(..., help="Attachment name (basename) to remove"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Remove an attachment from the active run."""
        try:
            result = BootstrapOps.enqueue_resource(
                Path.cwd(),
                action="rm",
                kind="attachment",
                value=name,
                name=name,
                run_id=run_id,
            )
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued unattach for run {result.run_id}: {name}")
