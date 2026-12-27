# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import io
import json
from collections.abc import Callable
from contextlib import redirect_stderr, redirect_stdout
from typing import Any

from vibey.cli.gh.services.interfaces.surfaces_interface import SurfacesInterface
from vibey.cli.gh.services.result import Result


class Surfaces(SurfacesInterface):
    """One executable capability contract projected through SDK, CLI, API, MCP, and webhooks."""

    CAPABILITIES = (
        "check",
        "install",
        "version",
        "trailer",
        "trailer-key",
        "merge-train",
        "pr-automation",
        "issue-automation",
        "conversation",
        "github-release",
        "promote",
        "realign",
        "reconcile-branches",
        "rulesets",
        "estimate",
    )

    SURFACES = ("mcp", "api", "cli", "sdk", "webhook")

    @staticmethod
    def _validate(capability: str, arguments: list[str]) -> None:
        if capability not in Surfaces.CAPABILITIES:
            raise ValueError(f"unknown capability: {capability}")
        if not all(isinstance(value, str) for value in arguments):
            raise TypeError("arguments must be strings")

    @staticmethod
    def invoke(
        capability: str,
        arguments: list[str] | None = None,
        *,
        main: Callable[[list[str]], int] | None = None,
    ) -> Result:
        """Python SDK entry point; all remote adapters delegate to this exact behavior."""
        argv = list(arguments or [])
        Surfaces._validate(capability, argv)
        from vibey.cli.gh.services.cli import Cli

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                code = (main or Cli.main)([capability, *argv])
            except SystemExit as exc:
                code = int(exc.code or 0)
        return Result(capability, code, stdout.getvalue(), stderr.getvalue())

    @classmethod
    def api_dispatch(cls, method: str, path: str, body: bytes = b"") -> tuple[int, dict[str, Any]]:
        """Dependency-free JSON API application callable from any WSGI/HTTP adapter."""
        if method == "GET" and path == "/v1/capabilities":
            return 200, {
                "capabilities": list(Surfaces.CAPABILITIES),
                "surfaces": list(Surfaces.SURFACES),
            }
        prefix = "/v1/capabilities/"
        if method != "POST" or not path.startswith(prefix):
            return 404, {"error": "not found"}
        capability = path[len(prefix) :]
        try:
            value = json.loads(body or b"{}")
            arguments = value.get("arguments", [])
            if not isinstance(arguments, list):
                raise TypeError("arguments must be an array")
            Surfaces._validate(capability, arguments)
            result = cls.invoke(capability, arguments)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            return 400, {"error": str(exc)}
        return 200, result.as_dict()

    @classmethod
    def mcp_dispatch(cls, request: dict[str, Any]) -> dict[str, Any]:
        """Handle MCP initialize, tools/list, and tools/call JSON-RPC requests."""
        request_id = request.get("id")
        method = request.get("method")
        if method == "initialize":
            result: Any = {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "vibey-gh", "version": "1"},
            }
        elif method == "tools/list":
            result = {"tools": [Surfaces._mcp_tool(name) for name in Surfaces.CAPABILITIES]}
        elif method == "tools/call":
            params = request.get("params", {})
            name = params.get("name", "")
            arguments = params.get("arguments", {}).get("arguments", [])
            try:
                Surfaces._validate(name, arguments)
                payload = cls.invoke(name, arguments).as_dict()
                result = {"content": [{"type": "text", "text": json.dumps(payload)}]}
            except (TypeError, ValueError) as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {"code": -32602, "message": str(exc)},
                }
        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": "method not found"},
            }
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    @staticmethod
    def _mcp_tool(name: str) -> dict[str, Any]:
        return {
            "name": name,
            "description": f"Invoke vibey-gh {name}",
            "inputSchema": {
                "type": "object",
                "properties": {"arguments": {"type": "array", "items": {"type": "string"}}},
                "additionalProperties": False,
            },
        }

    @staticmethod
    def parity() -> dict[str, tuple[str, ...]]:
        """Machine-readable matrix; adapters are shared implementations, not help stubs."""
        return {name: Surfaces.SURFACES for name in Surfaces.CAPABILITIES}
