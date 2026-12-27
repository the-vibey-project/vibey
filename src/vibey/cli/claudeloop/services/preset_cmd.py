# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.preset_cmd_interface import PresetCmdInterface


class PresetCmd(PresetCmdInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.preset_cmd`."""

    @staticmethod
    def preset_cmd(
        preset: str = typer.Argument(..., help="Preset name: low|medium|high"),
        run_id: str | None = typer.Option(None, "--run-id"),
    ) -> None:
        """Queue a mid-run preset (model+effort) change at the next turn boundary."""
        try:
            result = BootstrapOps.enqueue_preset(Path.cwd(), preset, run_id=run_id)
        except (FileNotFoundError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Queued set_preset for run {result.run_id}: {preset}")
