# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.unwind_interface import UnwindInterface


class Unwind(UnwindInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.unwind`."""

    @staticmethod
    def unwind(
        to: str = typer.Option(..., "--to", help="Save point number, sha prefix, or label"),
        run_id: str | None = typer.Option(None, "--run-id"),
        backup: bool = typer.Option(
            True, "--backup/--no-backup", help="Create a backup ref before resetting"
        ),
        cwd_dir: Path | None = typer.Option(
            None,
            "--cwd",
            exists=True,
            file_okay=False,
            help="Effective working directory (default: current directory)",
        ),
    ) -> None:
        """Unwind the worktree to a prior save point (refuses while a run is active)."""
        cwd = cwd_dir.resolve() if cwd_dir is not None else Path.cwd()
        try:
            result = BootstrapOps.unwind_savepoint(cwd, to, backup=backup, run_id=run_id)
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        typer.echo(f"Restored save point #{result['to_n']} ({result['restored_sha'][:12]})")
        if result["backup_ref"]:
            typer.echo(f"Backup ref: {result['backup_ref']}")
