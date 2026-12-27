# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.unwind_support_interface import UnwindSupportInterface
from vibey.domain.codexloop.models.configuration_error import ConfigurationError


class UnwindSupport(UnwindSupportInterface):
    """``codexloop unwind`` — reset the worktree to a save point."""

    @staticmethod
    def unwind(
        ctx: typer.Context,
        to: str = typer.Argument(..., help="Save point number, sha prefix, or label."),
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
        backup: bool = typer.Option(True, "--backup/--no-backup", help="Keep a backup ref."),
    ) -> None:
        """Hard-reset to a save point. Refuses while a run is live."""
        composition = CodexloopComposition.current(ctx)
        try:
            result = composition.unwind_savepoint(to, run_id=run_id, backup=backup)
        except (ConfigurationError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"restored {result.restored_sha} (savepoint {result.to.n})")
        if result.backup_ref:
            typer.echo(f"backup {result.backup_ref}")
