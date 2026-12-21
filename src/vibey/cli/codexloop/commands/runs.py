# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""``codexloop runs``."""

from __future__ import annotations

import typer

from vibey.bootstrap.codexloop.bootstrap import list_run_records
from vibey.cli.codexloop.render import render_runs


def runs() -> None:
    """List run directories under .codexloop/runs/."""
    typer.echo(render_runs(list_run_records()))
