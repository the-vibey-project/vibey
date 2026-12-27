# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.snapshot_support_interface import (
    SnapshotSupportInterface,
)
from vibey.domain.codexloop.models.configuration_error import ConfigurationError


class SnapshotSupport(SnapshotSupportInterface):
    """``codexloop snapshot`` — copy the workspace excluding ``.codexloop/``."""

    @staticmethod
    def snapshot(
        ctx: typer.Context,
        name: str | None = typer.Argument(None, help="Snapshot name (default: timestamp)."),
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
        restore: str | None = typer.Option(None, "--restore", help="Restore a named snapshot."),
    ) -> None:
        """Create or restore a filesystem snapshot for the active run."""
        composition = CodexloopComposition.current(ctx)
        try:
            if restore is not None:
                composition.restore_run_snapshot(restore, run_id=run_id)
                typer.echo(f"restored snapshot {restore}")
                return
            path = composition.take_snapshot(run_id=run_id, name=name)
        except (ConfigurationError, FileNotFoundError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"snapshot → {path}")
