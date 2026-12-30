# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Hand-rolled line-delimited JSON-RPC 2.0 MCP server over the hub API (ADR-0100).

Adds zero external MCP SDK dependency: the stdio transport is newline-delimited JSON-RPC 2.0 with
four request methods (`initialize`, `ping`, `tools/list`, `tools/call`) and notifications
(`notifications/initialized`, `notifications/cancelled`). Every tool call goes through
`HostToolsInterface.build_call` and `HubGatewayInterface.call` using the scoped agent principal.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from typing import Any, TextIO
from uuid import uuid4

from vibey.domain.engine.models.host_tool_error import HostToolError
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.domain.engine.services.host_tools import HostTools
from vibey.domain.engine.services.interfaces.host_tools_interface import HostToolsInterface
from vibey.infrastructure.engine.controllers.interfaces.mcp_stdio_server_interface import (
    McpStdioServerInterface,
)
from vibey.infrastructure.engine.services.hub_gateway import HubGateway
from vibey.infrastructure.engine.services.interfaces.hub_gateway_interface import (
    HubGatewayInterface,
)
from vibey.jsonrpc.runners.models.errors_support import ErrorsSupport
from vibey.jsonrpc.runners.models.rpc_error import RpcError
from vibey.jsonrpc.runners.services.interfaces.json_rpc_codec_interface import JsonRpcCodecInterface
from vibey.jsonrpc.runners.services.json_rpc_codec import JsonRpcCodec
from vibey.mcp.runners.models.protocol_support import ProtocolSupport


class McpStdioServer(McpStdioServerInterface):
    """Line-delimited JSON-RPC 2.0 MCP server backed by `HubGatewayInterface`.

    Declared by `interfaces/stdio_server_interface.py::McpStdioServerInterface`.
    """

    def __init__(
        self,
        *,
        gateway: HubGatewayInterface = HubGateway.hub_gateway(),
        tools: HostToolsInterface = HostTools.host_tool_catalog(),
        instructions: str = HostTools.HOST_INSTRUCTIONS,
        request_id_factory: Callable[[], str] = lambda: f"mcp-{uuid4()}",
        max_response_chars: int = HostTools.MAX_RESPONSE_CHARS,
        codec: JsonRpcCodecInterface = JsonRpcCodec.codec(),
    ) -> None:
        self._gateway = gateway
        self._tools = tools
        self._instructions = instructions
        self._request_id_factory = request_id_factory
        self._max_response_chars = max_response_chars
        self._codec = codec

    def serve(self, stdin: TextIO, stdout: TextIO) -> None:
        """Read newline-delimited JSON-RPC messages from `stdin` and write replies to `stdout`."""
        for raw_line in stdin:
            reply = self.handle_line(raw_line)
            if reply is not None:
                stdout.write(reply + "\n")
                stdout.flush()

    def handle_line(self, line: str) -> str | None:
        if self._codec.is_blank(line):
            return None
        try:
            parsed = self._codec.decode(line)
        except RpcError as exc:
            return self._codec.encode(self._codec.error(None, exc.code, exc.message))
        response = self.handle(parsed)
        return self._codec.encode(response) if response is not None else None

    def handle(self, message: Mapping[str, Any]) -> dict[str, Any] | None:
        msg_id = message.get("id")
        invalid = self._codec.validate(message)
        if invalid is not None:
            return invalid
        method: str = message["method"]
        params = message.get("params")

        # Notifications carry no `id` and never receive a reply.
        if "id" not in message:
            return None

        if params is not None and not isinstance(params, Mapping):
            return self._codec.error(
                msg_id, ErrorsSupport.INVALID_PARAMS, "Invalid params: expected JSON object"
            )
        params_map: Mapping[str, Any] = params if isinstance(params, Mapping) else {}

        if method == "initialize":
            return self._codec.ok(msg_id, self._initialize(params_map))
        if method == "ping":
            return self._codec.ok(msg_id, {})
        if method == "tools/list":
            scopes = self._gateway.agent_scopes()
            return self._codec.ok(msg_id, {"tools": self._tools.mcp_definitions(scopes)})
        if method == "tools/call":
            return self._call_tool(msg_id, params_map)
        return self._codec.error(
            msg_id, ErrorsSupport.METHOD_NOT_FOUND, f"Method not found: {method}"
        )

    def _initialize(self, params: Mapping[str, Any]) -> dict[str, Any]:
        requested = params.get("protocolVersion")
        negotiated = (
            requested
            if isinstance(requested, str) and requested in ProtocolSupport.SUPPORTED_PROTOCOLS
            else ProtocolSupport.LATEST_PROTOCOL
        )
        return {
            "protocolVersion": negotiated,
            "capabilities": {
                "tools": {"listChanged": False},
            },
            "serverInfo": {
                "name": "vibey",
                "title": "vibey hub MCP server",
                "version": VibeyVersion.CURRENT,
            },
            "instructions": self._instructions,
        }

    def _call_tool(self, msg_id: Any, params: Mapping[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        if not isinstance(name, str) or not name.strip():
            return self._codec.error(
                msg_id,
                ErrorsSupport.INVALID_PARAMS,
                "Invalid params: tools/call requires string 'name'",
            )
        arguments = params.get("arguments")
        if arguments is not None and not isinstance(arguments, Mapping):
            return self._codec.error(
                msg_id,
                ErrorsSupport.INVALID_PARAMS,
                "Invalid params: 'arguments' must be a JSON object",
            )
        scopes = self._gateway.agent_scopes()
        tool = self._tools.by_name(name)
        if tool is not None and tool.scope not in scopes:
            return self._tool_result(
                msg_id,
                f"refused: tool {name!r} requires scope {tool.scope.value!r}, which is not "
                "granted to the agent principal on this hub",
                is_error=True,
            )
        try:
            call = self._tools.build_call(
                name,
                arguments,
                request_id=self._request_id_factory(),
            )
        except HostToolError as exc:
            return self._tool_result(msg_id, str(exc), is_error=True)

        try:
            response = self._gateway.call(call)
        except VibeyError as exc:
            return self._tool_result(msg_id, str(exc), is_error=True)
        except Exception as exc:  # noqa: BLE001 -- one failed call must not end the server
            return self._tool_result(
                msg_id, f"the call failed ({type(exc).__name__}: {exc})", is_error=True
            )

        if not response.ok:
            return self._tool_result(
                msg_id,
                f"hub refused ({response.status_code}): {response.text}",
                is_error=True,
            )
        return self._tool_result(msg_id, response.text, is_error=False)

    def _tool_result(self, msg_id: Any, text: str, *, is_error: bool) -> dict[str, Any]:
        bounded = self._tools.truncate(text, limit=self._max_response_chars)
        return self._codec.ok(
            msg_id,
            {
                "content": [{"type": "text", "text": bounded}],
                "isError": is_error,
            },
        )

    @classmethod
    @functools.cache
    def mcp_stdio_server(cls) -> McpStdioServer:
        return McpStdioServer()
