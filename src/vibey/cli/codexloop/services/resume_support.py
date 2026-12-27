# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import typer

from vibey.application.codexloop.services.resume_thread import ResumeThread
from vibey.application.codexloop.services.run_plan_support import RunPlanSupport
from vibey.bootstrap.codexloop.services.bootstrap import Bootstrap
from vibey.cli.codexloop.services.asyncio_support import AsyncioSupport
from vibey.cli.codexloop.services.interfaces.resume_support_interface import ResumeSupportInterface
from vibey.cli.codexloop.services.render_support import RenderSupport
from vibey.domain.codexloop.models.most_recent import MostRecent


class ResumeSupport(ResumeSupportInterface):
    """``codexloop resume [<thread-id> | --last]``."""

    @staticmethod
    @AsyncioSupport.async_command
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
        ctx = Bootstrap.build_runner(transport=transport)
        if thread_id is not None:
            result = await ResumeThread.resume_thread(ctx, thread_id)
        else:
            result = await RunPlanSupport.run_plan(ctx, MostRecent(), "")
        typer.echo(RenderSupport.render_result(result))
        return result
