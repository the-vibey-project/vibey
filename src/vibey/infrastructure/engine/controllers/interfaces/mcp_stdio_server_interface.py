# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `McpStdioServer` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, TextIO, runtime_checkable


@runtime_checkable
class McpStdioServerInterface(Protocol):
    def serve(self, stdin: TextIO, stdout: TextIO) -> None:
        """Read newline-delimited JSON-RPC messages from `stdin` and write replies to `stdout`."""
        ...

    def handle_line(self, line: str) -> str | None: ...

    def handle(self, message: Mapping[str, Any]) -> dict[str, Any] | None: ...

    @classmethod
    def mcp_stdio_server(cls) -> McpStdioServerInterface: ...
