# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.model_cmd_support_interface import (
    ModelCmdSupportInterface,
)
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.set_model import SetModel


class ModelCmdSupport(ModelCmdSupportInterface):
    """``codexloop model`` — enqueue SetModel."""

    @staticmethod
    def model_cmd(
        ctx: typer.Context,
        model: str = typer.Argument(..., help="Model name."),
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
    ) -> None:
        """Queue a model change for the next control boundary."""
        composition = CodexloopComposition.current(ctx)
        try:
            path = composition.enqueue_run_control(SetModel(model=model), run_id=run_id)
        except ConfigurationError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"queued → {path}")
