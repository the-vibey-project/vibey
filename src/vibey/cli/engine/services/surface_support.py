# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

import typer

from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.surface_support_interface import SurfaceSupportInterface

if TYPE_CHECKING:
    from vibey.cli.engine.services.surface_dead_letters_command import SurfaceDeadLettersCommand
    from vibey.cli.engine.services.surface_ping_command import SurfacePingCommand
    from vibey.cli.engine.services.surface_requeue_command import SurfaceRequeueCommand
    from vibey.cli.engine.services.surface_serve_command import SurfaceServeCommand


class SurfaceSupport(SurfaceSupportInterface):
    """`vibey surface`: look after the sovereign surfaces' lanes (ADR-0047 §9).

    `serve` runs lanes, `ping` asks each who it is, and `requeue` grants a parked operation.

    `dead-letters` lists the operations a lane gave up on. It reads the database, not a lane,
    so it works while a lane is down. The human reading comes first; `--json` is the same
    result for a program (doctrine 7).
    """

    @classmethod
    @functools.cache
    def dead_letters_instance(cls) -> SurfaceDeadLettersCommand:
        from vibey.cli.engine.services.surface_dead_letters_command import (
            SurfaceDeadLettersCommand,
        )

        return SurfaceDeadLettersCommand()

    @classmethod
    @functools.cache
    def serve_instance(cls) -> SurfaceServeCommand:
        from vibey.cli.engine.services.surface_serve_command import SurfaceServeCommand

        return SurfaceServeCommand()

    @classmethod
    @functools.cache
    def ping_instance(cls) -> SurfacePingCommand:
        from vibey.cli.engine.services.surface_ping_command import SurfacePingCommand

        return SurfacePingCommand()

    @classmethod
    @functools.cache
    def requeue_instance(cls) -> SurfaceRequeueCommand:
        from vibey.cli.engine.services.surface_requeue_command import SurfaceRequeueCommand

        return SurfaceRequeueCommand()

    surface_app = typer.Typer(name="surface", invoke_without_command=True)

    @staticmethod
    @surface_app.callback(invoke_without_command=True)
    def surface(ctx: typer.Context) -> None:
        """Look after the sovereign surfaces' lanes."""
        # Module-level functions from here down because typer builds a command from a
        # plain function's signature. They hold no logic; the command class does.
        if ctx.invoked_subcommand is None:
            typer.echo(ctx.get_help())
            raise typer.Exit()

    @staticmethod
    @surface_app.command("dead-letters")
    def surface_dead_letters(
        surface: Annotated[
            str | None, typer.Option("--surface", help="Only this surface's operations.")
        ] = None,
        include_answered: Annotated[
            bool, typer.Option("--all", help="Include the ones a person has already answered.")
        ] = False,
        limit: Annotated[
            int, typer.Option("--limit", "-n", min=1, max=1000, help="At most this many.")
        ] = 100,
        as_json: Annotated[
            bool, typer.Option("--json", help="Print JSON: every column of every row.")
        ] = False,
    ) -> None:
        """List the operations a surface lane gave up on, newest first."""
        with Errors.guard():
            asyncio.run(
                SurfaceSupport.dead_letters_instance().run(
                    surface=surface,
                    include_answered=include_answered,
                    limit=limit,
                    as_json=as_json,
                )
            )

    @staticmethod
    @surface_app.command("serve")
    def surface_serve(
        name: Annotated[str | None, typer.Argument(help="The surface to serve.")] = None,
        all_: Annotated[
            bool, typer.Option("--all", help="Serve every surface's lane in this process.")
        ] = False,
    ) -> None:
        """Run a surface's lane until it is stopped."""
        with Errors.guard():
            command = SurfaceSupport.serve_instance()
            names = command.names(name, all_)
            code = asyncio.run(command.run(names, asyncio.Event()))
        raise typer.Exit(code)

    @staticmethod
    @surface_app.command("ping")
    def surface_ping(
        name: Annotated[str | None, typer.Argument(help="The surface to ask.")] = None,
        all_: Annotated[bool, typer.Option("--all", help="Ask every surface's lane.")] = False,
        as_json: Annotated[bool, typer.Option("--json", help="Print one JSON document.")] = False,
    ) -> None:
        """Ask a surface's lane who it is."""
        with Errors.guard():
            names = SurfaceSupport.serve_instance().names(name, all_)
            code = asyncio.run(SurfaceSupport.ping_instance().run(names, as_json=as_json))
        raise typer.Exit(code)

    @staticmethod
    @surface_app.command("requeue")
    def surface_requeue(
        dead_letter_id: Annotated[
            UUID, typer.Argument(help="The parked operation's id, from `dead-letters`.")
        ],
        answered_by: Annotated[
            str | None, typer.Option("--by", help="Who grants it; $USER when not given.")
        ] = None,
    ) -> None:
        """Grant a parked operation: send it to its lane again."""
        with Errors.guard():
            code = asyncio.run(
                SurfaceSupport.requeue_instance().run(dead_letter_id, answered_by=answered_by)
            )
        raise typer.Exit(code)
