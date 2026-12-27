# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Contracts for concrete Claude infrastructure adapters."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from vibey.application.claudeloop.services.interfaces.agent_gateway_interface import (
    AgentGatewayInterface,
)


@runtime_checkable
class ClaudeAgentGatewayInterface(AgentGatewayInterface, Protocol):
    def set_event_listener(self, on_event: Any | None) -> None: ...

    def resolve_tool_approval(self, request_id: str, *, allow: bool, reason: str = ...) -> bool: ...
