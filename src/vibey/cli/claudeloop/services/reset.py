# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.reset_interface import ResetInterface


class Reset(ResetInterface):
    """Wipe the local `.claudeloop/` control plane for a project."""

    @staticmethod
    def reset(
        yes: bool = typer.Option(
            False,
            "--yes",
            help="Required confirmation — deletes the entire project .claudeloop/ tree",
        ),
    ) -> None:
        """Delete `.claudeloop/` (runs, state, locks). Refuses if a run is live."""
        cwd = Path.cwd()
        try:
            result = BootstrapOps.reset_project_state(cwd, yes=yes)
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Removed {result['path']}")
