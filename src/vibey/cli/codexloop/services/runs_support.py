# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.interfaces.runs_support_interface import RunsSupportInterface
from vibey.cli.codexloop.services.render_support import RenderSupport


class RunsSupport(RunsSupportInterface):
    """``codexloop runs``."""

    @staticmethod
    def runs() -> None:
        """List run directories under .codexloop/runs/."""
        typer.echo(RenderSupport.render_runs(Bootstrap.list_run_records()))
