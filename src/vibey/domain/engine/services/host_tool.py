# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.services.interfaces.host_tool_interface import HostToolInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.host_arg_spec import HostArgSpec


@dataclass(frozen=True, slots=True)
class HostTool(HostToolInterface):
    name: str
    title: str
    description: str
    scope: HubScope
    method: Literal["GET", "POST"]
    route: str
    args: tuple[HostArgSpec, ...] = ()
    read_only: bool = True
    destructive: bool = False
    inject_request_id: bool = False
    open_world: bool = False
    """Whether the tool reaches beyond vibey: only the hub's web search and fetch do."""
    mode_scope: HubScope | None = None
    """The scope an ACP session's mode must hold to run it, when not `scope` itself: a search
    needs the hub's `web`, but to a session it is a read (`view`). See `session_scope`."""

    @property
    def session_scope(self) -> HubScope:
        """The scope a session's mode must hold (`acp/modes.py::AcpModes.admits`)."""
        return self.mode_scope if self.mode_scope is not None else self.scope

    def mcp_definition(self) -> dict[str, Any]:
        properties = {arg.name: arg.json_schema() for arg in self.args}
        required = [arg.name for arg in self.args if arg.required]
        input_schema: dict[str, Any] = {
            "type": "object",
            "properties": properties,
            "additionalProperties": False,
        }
        if required:
            input_schema["required"] = required
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "inputSchema": input_schema,
            "annotations": {
                "title": self.title,
                "readOnlyHint": self.read_only,
                "destructiveHint": self.destructive,
                "idempotentHint": self.read_only or self.inject_request_id,
                "openWorldHint": self.open_world,
            },
        }
