# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.stop_support_interface import StopSupportInterface


class StopSupport(StopSupportInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.stop_support`."""

    @staticmethod
    def stop(
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id"),
        cwd_dir: Path | None = typer.Option(
            None,
            "--cwd",
            exists=True,
            file_okay=False,
            help="Effective working directory (default: current directory)",
        ),
    ) -> None:
        """Request a soft stop of the active (or specified) run.

        The runner finishes the current turn or aborts a wait, writes
        stop-summary.md, and exits."""
        cwd = cwd_dir.resolve() if cwd_dir is not None else Path.cwd()
        try:
            result = BootstrapOps.enqueue_stop(cwd, run_id)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Stop requested for run {result.run_id}")
