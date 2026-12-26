# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.wind_down_cmd_support_interface import (
    WindDownCmdSupportInterface,
)
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.wind_down_command import WindDownCommand


class WindDownCmdSupport(WindDownCmdSupportInterface):
    """``codexloop wind-down`` — enqueue a WindDownCommand control command."""

    @staticmethod
    def wind_down(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
        reason: str | None = typer.Option(
            None,
            "--reason",
            help="Reason for wind-down (e.g., 'capacity exhausted', 'smoke test').",
        ),
    ) -> None:
        """Request a graceful wind-down at the next control boundary.

        The run finishes the current turn, writes a handoff marker naming every
        artifact produced, and exits with code 75 so a supervisor can distinguish
        "hand this run off elsewhere" from "it failed" or "the operator hard-stopped it".
        """
        composition = CodexloopComposition.current(ctx)
        if reason is None:
            reason = "operator request"
        try:
            cmd = WindDownCommand(reason=reason)
            path = composition.enqueue_run_control(cmd, run_id=run_id)
        except (ConfigurationError, ValueError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"queued wind-down → {path}")
