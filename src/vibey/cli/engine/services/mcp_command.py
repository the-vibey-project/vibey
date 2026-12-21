# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Self, TextIO

from vibey.cli.engine.services.interfaces.mcp_command_interface import McpCommandInterface
from vibey.domain.engine.models.session_web_state import SessionWebState
from vibey.domain.engine.services.host_tools import HostTools
from vibey.infrastructure.engine.controllers.mcp_stdio_server import McpStdioServer
from vibey.infrastructure.engine.services.interfaces.mcp_stdio_server_interface import (
    McpStdioServerInterface,
)
from vibey.infrastructure.engine.services.interfaces.session_web_access_interface import (
    SessionWebAccessInterface,
)
from vibey.infrastructure.engine.services.session_web_access import SessionWebAccess
from vibey.infrastructure.engine.services.session_web_gateway import (
    SessionHubFactory,
    SessionWebGateway,
)


class McpCommand(McpCommandInterface):
    """Runs the stdio MCP server over standard input and standard output.

    Declared by `interfaces/mcp_interface.py::McpCommandInterface`.
    """

    def __init__(
        self,
        *,
        server: McpStdioServerInterface = McpStdioServer.mcp_stdio_server(),
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
        access: SessionWebAccessInterface | None = None,
    ) -> None:
        self._server = server
        self._stdin = stdin
        self._stdout = stdout
        self._access = access

    @classmethod
    def web(
        cls,
        environ: Mapping[str, str],
        token_file: Path | None,
        *,
        hub: SessionHubFactory | None = None,
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
    ) -> Self:
        """The web-only server for the session `environ` describes; `token_file`, when given,
        stands for `VIBEY_WEB_TOKEN_FILE`."""
        from vibey.cli.engine.services.mcp import Mcp

        if token_file is not None:
            environ = {**environ, SessionWebState.TOKEN_FILE_VARIABLE: str(token_file)}
        access = SessionWebAccess.from_environment(environ)
        gateway = SessionWebGateway(access, hub=hub if hub is not None else Mcp.SESSION_HUB)
        server = McpStdioServer(
            gateway=gateway,
            tools=HostTools.web_tool_catalog(),
            instructions=HostTools.SESSION_WEB_INSTRUCTIONS,
        )
        return cls(server=server, stdin=stdin, stdout=stdout, access=access)

    @property
    def access(self) -> SessionWebAccessInterface | None:
        """The session's web access, for `--scope web`; None for the agent's server."""
        return self._access

    def run(self) -> None:
        in_stream = self._stdin if self._stdin is not None else sys.stdin
        out_stream = self._stdout if self._stdout is not None else sys.stdout
        self._server.serve(in_stream, out_stream)
