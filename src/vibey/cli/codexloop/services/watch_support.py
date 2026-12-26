# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json

import typer

from vibey.cli.codexloop.services.codexloop_composition import CodexloopComposition
from vibey.cli.codexloop.services.interfaces.codexloop_composition_interface import (
    CodexloopCompositionInterface,
)
from vibey.cli.codexloop.services.interfaces.watch_support_interface import WatchSupportInterface


class WatchSupport(WatchSupportInterface):
    """``codexloop watch`` — print current run state (one-shot or continuous)."""

    @staticmethod
    def watch(
        ctx: typer.Context,
        run_id: str | None = typer.Argument(None, help="Run id. Defaults to the latest run."),
        replay: bool = typer.Option(
            False,
            "--replay",
            help="Open the Textual stream UI against the run event log.",
        ),
        follow: bool = typer.Option(
            False,
            "--follow",
            "-f",
            help="Keep printing state whenever it changes until the run exits.",
        ),
        interval: float = typer.Option(
            1.0,
            "--interval",
            min=0.1,
            help="Poll interval in seconds when --follow is set.",
        ),
    ) -> None:
        """Show a snapshot of persisted run state."""
        composition = CodexloopComposition.current(ctx)
        if replay:
            composition.run_stream_ui_for_events(composition.events_path_for_run(run_id))
            return
        if follow:
            WatchSupport._follow(run_id, interval=interval, composition=composition)
            return
        state = composition.read_run_state(run_id)
        if not state:
            typer.echo("no run state")
            raise typer.Exit(1)
        typer.echo(json.dumps(state, indent=2, default=str))

    @staticmethod
    def _follow(
        run_id: str | None, *, interval: float, composition: CodexloopCompositionInterface
    ) -> None:
        last: dict[str, object] | None = None
        saw_state = False
        while True:
            state = composition.read_run_state(run_id)
            if state and state != last:
                typer.echo(json.dumps(state, indent=2, default=str))
                last = state
                saw_state = True
            if saw_state and not composition.run_is_live(run_id):
                return
            if not saw_state and not state:
                typer.echo("no run state")
                raise typer.Exit(1)
            composition.sleep(interval)
