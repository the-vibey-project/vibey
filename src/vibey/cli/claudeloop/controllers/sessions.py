# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.application.claudeloop.services.list_sessions import ListSessions
from vibey.bootstrap.claudeloop.services.runner_context import RunnerContext
from vibey.cli.claudeloop.controllers.interfaces.sessions_interface import SessionsInterface
from vibey.cli.claudeloop.services.render import Render


class Sessions(SessionsInterface):
    """The module-level members that lived in `vibey.cli.claudeloop.controllers.sessions`."""

    app = typer.Typer(add_completion=False)

    @staticmethod
    @app.callback(invoke_without_command=True)
    def sessions(
        ctx: typer.Context,
        cwd: str | None = typer.Option(
            None, "--cwd", help="Directory to list sessions for (default: current directory)"
        ),
    ) -> None:
        """List known Claude Code sessions, read-only — never mutates or drives
        a session, just shows what's there."""
        if ctx.invoked_subcommand is not None:
            return
        catalog = RunnerContext.build_session_catalog()
        refs = ListSessions.list_sessions(catalog, cwd)
        typer.echo(Render.render_session_list(refs))
