# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.effort_cmd_support_interface import (
    EffortCmdSupportInterface,
)
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.effort import Effort
from vibey.domain.codexloop.models.set_effort import SetEffort


class EffortCmdSupport(EffortCmdSupportInterface):
    """``codexloop effort`` — enqueue SetEffort."""

    @staticmethod
    def effort_cmd(
        ctx: typer.Context,
        effort: str = typer.Argument(..., help="Effort level."),
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
    ) -> None:
        """Queue an effort change for the next control boundary."""
        composition = CodexloopComposition.current(ctx)
        try:
            value = Effort(effort)
            path = composition.enqueue_run_control(SetEffort(effort=value), run_id=run_id)
        except (ConfigurationError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"queued → {path}")
