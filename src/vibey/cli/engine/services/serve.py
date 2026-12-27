# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import asyncio
import functools
from typing import TYPE_CHECKING, Annotated, Final

import typer

if TYPE_CHECKING:
    pass
    from vibey.cli.engine.services.serve_command import ServeCommand
from vibey.cli.engine.services.deferred_hub_app_factory import DeferredHubAppFactory
from vibey.cli.engine.services.interfaces.serve_interface import ServeInterface


class Serve(ServeInterface):
    """`vibey serve`: the hub, the one HTTP surface `vibey mcp`, `vibey acp` and every other hub client reach (ADR-0067).

    It listens on the loopback interface. Leaving it takes two things, both deliberate: an
    explicit `--host <address>` on the command line, and `[hub] lan = true` in `vibey.toml`;
    an address the file does not declare is refused (exit 2). A repository's file alone never
    opens the LAN: without `--host` the hub binds loopback whatever the file says. Every route is
    under `/api/v1`, answers only a `Host` it expects, and names its caller before it runs:
    the host's own programs present the token in the hub's state directory (printed at
    start); devices on the network pair (ADR-0067's pairing, a later change).

    Everything it says comes from the services and presenters the CLI already uses -- the
    documents are the ones `--json` prints -- so a client reads one contract whichever way
    it asks (doctrine 7). `vibey serve --openapi` prints the OpenAPI 3.1 document and exits,
    with no database; it is committed at `docs/reference/hub-api.json`.

    This module is the composition for the hub: it is the one layer that may reach the CLI's
    presenters, the TUI's dashboard read and the infrastructure together.
    """

    DOCTOR_SCOPE: Final = (
        "the checks the hub runs itself; `vibey doctor` on the host is the full check"
    )

    """What the hub's doctor document says about its own reach (10.f)."""

    @classmethod
    @functools.cache
    def deferred_hub_app(cls) -> DeferredHubAppFactory:
        return DeferredHubAppFactory()

    @classmethod
    @functools.cache
    def serve_instance(cls) -> ServeCommand:
        from vibey.cli.engine.services.serve_command import ServeCommand

        return ServeCommand()

    """The command `vibey serve` runs. Annotated with the interface so `mypy --strict` checks
the class against its declared seam."""

    @staticmethod
    def serve(
        host: Annotated[
            str | None,
            typer.Option(
                "--host",
                help="Address to listen on. Default loopback (127.0.0.1); any other address "
                "needs [hub] lan = true in vibey.toml.",
            ),
        ] = None,
        port: Annotated[
            int | None,
            typer.Option("--port", help="Port to listen on. Default [hub] port, else 8765."),
        ] = None,
        openapi: Annotated[
            bool,
            typer.Option("--openapi", help="Print the OpenAPI 3.1 document and exit; no database."),
        ] = False,
    ) -> None:
        """Serve the hub: the HTTP API `vibey mcp`, `vibey acp` and every other hub client reach, loopback by default."""
        # A module-level function because typer builds the command from a plain function's
        # signature. It holds no logic; the command class does.
        if openapi:
            typer.echo(Serve.serve_instance().openapi(), nl=False)
            return
        asyncio.run(Serve.serve_instance().run(host=host, port=port))
