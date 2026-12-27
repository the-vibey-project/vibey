# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.interfaces.logs_support_interface import LogsSupportInterface
from vibey.cli.codexloop.services.render_support import RenderSupport


class LogsSupport(LogsSupportInterface):
    """``codexloop logs [run-id]``."""

    @staticmethod
    def logs(
        run_id: str | None = typer.Argument(None, help="Run id. Defaults to the latest run."),
    ) -> None:
        """Print events.jsonl for a run."""
        typer.echo(RenderSupport.render_logs(Bootstrap.read_run_events(run_id)))
