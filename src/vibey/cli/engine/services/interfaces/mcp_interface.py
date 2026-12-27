# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Mcp` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.cli.engine.models.mcp_scope import McpScope
    from vibey.cli.engine.services.interfaces.mcp_command_interface import McpCommandInterface


@runtime_checkable
class McpInterface(Protocol):
    @classmethod
    def mcp_command(cls) -> McpCommandInterface: ...

    @staticmethod
    def mcp(scope: McpScope | None = ..., token_file: Path | None = ...) -> None:
        """Serve the Model Context Protocol (MCP) over stdio as the scoped agent principal."""
        ...
