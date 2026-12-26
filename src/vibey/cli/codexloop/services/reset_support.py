# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.reset_support_interface import ResetSupportInterface
from vibey.domain.codexloop.models.configuration_error import ConfigurationError


class ResetSupport(ResetSupportInterface):
    """``codexloop reset`` — create a labeled savepoint of the current tree."""

    @staticmethod
    def reset(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
        label: str = typer.Option("reset", "--label", help="Savepoint label."),
    ) -> None:
        """Record a savepoint (commit if dirty, else ref-tag only)."""
        composition = CodexloopComposition.current(ctx)
        try:
            point = composition.create_savepoint(
                label=label, run_id=run_id, summary="operator reset"
            )
        except ConfigurationError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        if point is None:
            typer.echo("not a git repository — no savepoint created")
            raise typer.Exit(1)
        kind = "commit" if point.committed else "ref-only"
        typer.echo(f"savepoint {point.n} ({kind}) {point.sha[:12]}")
