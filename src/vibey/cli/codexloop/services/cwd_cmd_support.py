# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.cwd_cmd_support_interface import CwdCmdSupportInterface
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.set_cwd import SetCwd


class CwdCmdSupport(CwdCmdSupportInterface):
    """``codexloop cwd`` — enqueue SetCwd."""

    @staticmethod
    def cwd_cmd(
        ctx: typer.Context,
        path: str = typer.Argument(..., help="Working directory path."),
        run_id: str | None = typer.Option(None, "--run-id", help="Target run id."),
    ) -> None:
        """Queue a cwd change for the next control boundary."""
        composition = CodexloopComposition.current(ctx)
        try:
            written = composition.enqueue_run_control(SetCwd(cwd=path), run_id=run_id)
        except ConfigurationError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"queued → {written}")
