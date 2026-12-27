# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import os
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer

from vibey.cli.engine.models.mcp_scope import McpScope
from vibey.cli.engine.services.interfaces.mcp_interface import McpInterface
from vibey.infrastructure.engine.services.session_hub_client import SessionHubClient
from vibey.infrastructure.engine.services.session_web_gateway import (
    SessionHubFactory,
)

if TYPE_CHECKING:
    from vibey.cli.engine.services.mcp_command import McpCommand


class Mcp(McpInterface):
    """`vibey mcp`: the stdio MCP server a frontier chat client launches (ADR-0100).

    A thin stdio JSON-RPC 2.0 wrapper over the hub API (`/api/v1`). It authenticates as the scoped
    agent principal (`<state_dir>/agent.token`), never the host token, so the hub enforces the
    configured `[hub] agent_scopes` ceiling (`view`, `answer`, `run` by default; never `spend`,
    `bump` or `workflows`).

    **`--scope web`** (SP-LOOPS Phase 6, Task 6; R3) is the server a claudeloop run's `vibey-web`
    connector starts, not a chat client's: it serves exactly `vibey_search` and `vibey_fetch`
    (`WEB_TOOL_CATALOG`), as the engine session's own web-only principal, never the agent's. It reads
    the hub's address from `VIBEY_HUB_URL` and the session's token file from `--token-file`, which
    stands for `VIBEY_WEB_TOKEN_FILE` (the worker gives both the same path); the token is read from
    that file on every call. A process with no web grant is served the two tools and told why on
    each call; nothing is sent.
    """

    SESSION_HUB: SessionHubFactory = SessionHubClient.for_access

    """How `--scope web` reaches the hub from a session's access; the tests stand a stub hub in."""

    @classmethod
    @functools.cache
    def mcp_command(cls) -> McpCommand:
        from vibey.cli.engine.services.mcp_command import McpCommand

        return McpCommand()

    @staticmethod
    def mcp(
        scope: Annotated[
            McpScope | None,
            typer.Option(
                "--scope",
                help="web: serve only vibey_search and vibey_fetch, as an engine session's own "
                "web-only principal (VIBEY_HUB_URL and its token file); for a claudeloop run's "
                "vibey-web connector, never a chat client",
            ),
        ] = None,
        token_file: Annotated[
            Path | None,
            typer.Option(
                "--token-file",
                help="With --scope web: the session's token file (stands for VIBEY_WEB_TOKEN_FILE)",
            ),
        ] = None,
    ) -> None:
        """Serve the Model Context Protocol (MCP) over stdio as the scoped agent principal."""
        # Module-level function because Typer builds the command from a plain function signature.
        from vibey.cli.engine.services.mcp_command import McpCommand

        if scope is None:
            if token_file is not None:
                raise typer.BadParameter("--token-file is only for --scope web")
            Mcp.mcp_command().run()
            return
        McpCommand.web(os.environ, token_file).run()
