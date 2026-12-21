# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""``codexloop resume [<thread-id> | --last]``."""

from __future__ import annotations

import typer

from vibey.application.codexloop.usecases.resume_thread import resume_thread
from vibey.application.codexloop.usecases.run_plan import run_plan
from vibey.bootstrap.codexloop.bootstrap import build_runner
from vibey.cli.codexloop.asyncio import async_command
from vibey.cli.codexloop.render import render_result
from vibey.domain.codexloop.session import MostRecent


@async_command
async def resume(
    thread_id: str | None = typer.Argument(None, help="Thread id to resume."),
    last: bool = typer.Option(False, "--last", help="Resume the most recent thread."),
    transport: str = typer.Option(
        "exec",
        "--transport",
        help="Agent transport: exec or app-server.",
    ),
) -> object:
    """Resume by explicit thread id (default) or the most recent catalog entry."""
    if thread_id is None and not last:
        typer.echo("Specify a thread id or --last.", err=True)
        raise typer.Exit(2)
    if thread_id is not None and last:
        typer.echo("Specify a thread id or --last, not both.", err=True)
        raise typer.Exit(2)
    ctx = build_runner(transport=transport)
    if thread_id is not None:
        result = await resume_thread(ctx, thread_id)
    else:
        result = await run_plan(ctx, MostRecent(), "")
    typer.echo(render_result(result))
    return result
