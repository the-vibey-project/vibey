# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""``codexloop logs [run-id]``."""

from __future__ import annotations

import typer

from vibey.bootstrap.codexloop.bootstrap import read_run_events
from vibey.cli.codexloop.render import render_logs


def logs(
    run_id: str | None = typer.Argument(None, help="Run id. Defaults to the latest run."),
) -> None:
    """Print events.jsonl for a run."""
    typer.echo(render_logs(read_run_events(run_id)))
