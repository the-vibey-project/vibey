# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.bootstrap.claudeloop.services.bootstrap_ops import BootstrapOps
from vibey.cli.claudeloop.services.interfaces.logs_interface import LogsInterface


class Logs(LogsInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.logs`."""

    @staticmethod
    def logs(
        run_id: str | None = typer.Option(None, "--run-id"),
        follow: bool = typer.Option(False, "--follow", "-f", help="Follow like tail -f"),
        chatter: bool = typer.Option(
            False, "--chatter", help="Only show chatter.* events (includes trace_id/turn_id)"
        ),
        cwd_dir: Path | None = typer.Option(
            None,
            "--cwd",
            exists=True,
            file_okay=False,
            help="Effective working directory (default: current directory)",
        ),
    ) -> None:
        """Tail the per-run events.jsonl stream (redacted, realtime)."""
        cwd = cwd_dir.resolve() if cwd_dir is not None else Path.cwd()
        try:
            BootstrapOps.tail_events(cwd, run_id=run_id, follow=follow, chatter_only=chatter)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        except KeyboardInterrupt:  # pragma: no cover
            raise typer.Exit(code=0) from None
