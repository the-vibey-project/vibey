# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.savepoints_support_interface import (
    SavepointsSupportInterface,
)
from vibey.domain.codexloop.models.configuration_error import ConfigurationError


class SavepointsSupport(SavepointsSupportInterface):
    """``codexloop savepoints`` — list git save points for a run."""

    @staticmethod
    def savepoints(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
    ) -> None:
        """List numbered git save points."""
        composition = CodexloopComposition.current(ctx)
        try:
            points = composition.list_savepoints(run_id=run_id)
        except ConfigurationError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        if not points:
            typer.echo("no savepoints")
            return
        for point in points:
            committed = "commit" if point.committed else "ref-only"
            typer.echo(f"{point.n}\t{point.sha[:12]}\t{committed}\t{point.label}\t{point.ref}")
