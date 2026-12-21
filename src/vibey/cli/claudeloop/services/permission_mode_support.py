# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.permission_mode_support_interface import (
    PermissionModeSupportInterface,
)


class PermissionModeSupport(PermissionModeSupportInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.permission_mode_support`."""

    @staticmethod
    def permission_mode(
        mode: str = typer.Argument(
            ..., help="Permission mode: bypass|manual|accept-edits|plan|auto"
        ),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Queue a mid-run permission-mode change at the next turn boundary."""
        try:
            result = BootstrapOps.enqueue_permission_mode(Path.cwd(), mode, run_id=run_id)
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued set_permission_mode for run {result.run_id}: {mode}")
