# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer

from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.loop_support_interface import LoopSupportInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.loop_service_command import LoopServiceCommand
    from vibey.cli.engine.services.loop_submit_command import LoopSubmitCommand


class LoopSupport(LoopSupportInterface):
    """`vibey loop`: work with one running loop (ADR-0046). `submit` sends it one run, and
    `vibey loop-service` serves one."""

    @classmethod
    @functools.cache
    def submit_instance(cls) -> LoopSubmitCommand:
        from vibey.cli.engine.services.loop_submit_command import LoopSubmitCommand

        return LoopSubmitCommand()

    @classmethod
    @functools.cache
    def service_instance(cls) -> LoopServiceCommand:
        from vibey.cli.engine.services.loop_service_command import LoopServiceCommand

        return LoopServiceCommand()

    @staticmethod
    def loop_service(
        loop: Annotated[str, typer.Option("--loop", help="sovereignloop or paidloop.")],
        role: Annotated[str, typer.Option("--role", help="all, router or seat.")] = "all",
        seat: Annotated[
            list[str] | None,
            typer.Option("--seat", help="The one declared seat to host (with --role seat)."),
        ] = None,
        capacity: Annotated[
            int | None,
            typer.Option("--capacity", min=1, help="Runs a hosted seat takes at once."),
        ] = None,
    ) -> None:
        """Serve one loop over the message bus until SIGTERM or SIGINT."""
        with Errors.guard():
            code = asyncio.run(
                LoopSupport.service_instance().run(
                    loop=loop, role=role, seats=tuple(seat or ()), capacity=capacity
                )
            )
        raise typer.Exit(code)

    loop_app = typer.Typer(name="loop", invoke_without_command=True)

    @staticmethod
    @loop_app.callback(invoke_without_command=True)
    def loop(ctx: typer.Context) -> None:
        """Work with one running loop."""
        # Module-level functions from here down because typer builds a command from a
        # plain function's signature. They hold no logic; the command class does.
        if ctx.invoked_subcommand is None:
            typer.echo(ctx.get_help())
            raise typer.Exit()

    @staticmethod
    @loop_app.command("submit")
    def loop_submit(
        prompt_file: Annotated[Path, typer.Argument(help="A plan or prompt file to run.")],
        engine: Annotated[
            str,
            typer.Option(
                "--engine",
                help="The adapter to pin this run to, such as claudeloop or gptossloop.",
            ),
        ],
        cwd: Annotated[
            Path | None,
            typer.Option("--cwd", help="The worktree to run in. Default: this directory."),
        ] = None,
        model: Annotated[
            str | None, typer.Option("--model", help="A model to pin (sovereignloop only).")
        ] = None,
        timeout_seconds: Annotated[
            int,
            typer.Option("--timeout-seconds", min=1, help="How long the run may take."),
        ] = 3600,
    ) -> None:
        """Send one pinned run through its loop and report how it ended."""
        with Errors.guard():
            code = asyncio.run(
                LoopSupport.submit_instance().run(
                    engine=engine,
                    prompt_file=prompt_file,
                    cwd=Path.cwd() if cwd is None else cwd,
                    model=model,
                    timeout_seconds=timeout_seconds,
                )
            )
        raise typer.Exit(code)
