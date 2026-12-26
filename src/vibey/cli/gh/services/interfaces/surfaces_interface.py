# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Surfaces` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable

    from vibey.cli.gh.services.interfaces.result_interface import ResultInterface


@runtime_checkable
class SurfacesInterface(Protocol):
    @staticmethod
    def invoke(
        capability: str,
        arguments: list[str] | None = ...,
        *,
        main: Callable[[list[str]], int] | None = ...,
    ) -> ResultInterface:
        """Python SDK entry point; all remote adapters delegate to this exact behavior."""
        ...

    @classmethod
    def api_dispatch(cls, method: str, path: str, body: bytes = ...) -> tuple[int, dict[str, Any]]:
        """Dependency-free JSON API application callable from any WSGI/HTTP adapter."""
        ...

    @classmethod
    def mcp_dispatch(cls, request: dict[str, Any]) -> dict[str, Any]:
        """Handle MCP initialize, tools/list, and tools/call JSON-RPC requests."""
        ...

    @staticmethod
    def parity() -> dict[str, tuple[str, ...]]:
        """Machine-readable matrix; adapters are shared implementations, not help stubs."""
        ...
