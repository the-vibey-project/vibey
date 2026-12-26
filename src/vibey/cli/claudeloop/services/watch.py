# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

import typer

from vibey.cli.claudeloop.services.claudeloop_composition import ClaudeloopComposition
from vibey.cli.claudeloop.services.interfaces.watch_interface import WatchInterface
from vibey.infrastructure.claudeloop.services.rundir import Rundir


class Watch(WatchInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.services.watch`."""

    @staticmethod
    def watch(
        ctx: typer.Context,
        run_id: str | None = typer.Option(None, "--run-id"),
        follow: bool = typer.Option(
            True, "--follow/--no-follow", "-f", help="Follow bus.jsonl like tail -f"
        ),
        stream: bool = typer.Option(
            False, "--stream", help="Full-screen Textual token stream (events.jsonl)"
        ),
        replay: bool = typer.Option(
            False, "--replay", help="Replay historical chatter.delta stream from disk"
        ),
        speed: float = typer.Option(
            1.0, "--speed", help="Replay speed (1.0=realtime pacing ticks; 0=as fast as possible)"
        ),
        cwd_dir: Path | None = typer.Option(
            None,
            "--cwd",
            exists=True,
            file_okay=False,
            help="Effective working directory (default: current directory)",
        ),
    ) -> None:
        """Subscribe to run state-change publications, or attach a stream UI.

        Other systems can also poll ``status.json`` or follow ``bus.jsonl`` directly
        without this CLI — this command is the human-friendly subscriber.
        """
        composition = ClaudeloopComposition.current(ctx)
        cwd = cwd_dir.resolve() if cwd_dir is not None else Path.cwd()
        try:
            if stream or replay:
                directory = Rundir.resolve_run_directory(cwd, run_id)
                events = directory.events_path
                if replay and not (composition.stdout_isatty or Watch.sys_stdout_isatty)():
                    composition.dump_transcript(events)
                    return
                composition.run_stream_ui(
                    events_path=events,
                    follow=follow and not replay,
                    replay=replay,
                    speed=speed,
                )
                return
            composition.watch_bus(cwd, run_id=run_id, follow=follow)
        except FileNotFoundError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        except RuntimeError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=1) from exc
        except KeyboardInterrupt:  # pragma: no cover
            raise typer.Exit(code=0) from None

    @staticmethod
    def sys_stdout_isatty() -> bool:
        import sys

        return bool(sys.stdout.isatty())
