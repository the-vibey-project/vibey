# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.codexloop_stop_interface import CodexloopStopInterface
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.stop import Stop


class CodexloopStop(CodexloopStopInterface):
    """``codexloop stop`` — enqueue a Stop control command."""

    @staticmethod
    def stop(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
    ) -> None:
        """Request a graceful stop at the next control boundary."""
        composition = CodexloopComposition.current(ctx)
        try:
            path = composition.enqueue_run_control(Stop(), run_id=run_id)
        except ConfigurationError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"queued stop → {path}")
