# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.interfaces.status_support_interface import StatusSupportInterface
from vibey.cli.codexloop.services.render_support import RenderSupport


class StatusSupport(StatusSupportInterface):
    """``codexloop status [run-id]``."""

    @staticmethod
    def status(
        run_id: str | None = typer.Argument(None, help="Run id. Defaults to the latest run."),
    ) -> None:
        """Show persisted state for a run."""
        typer.echo(RenderSupport.render_status(Bootstrap.read_run_record(run_id)))
