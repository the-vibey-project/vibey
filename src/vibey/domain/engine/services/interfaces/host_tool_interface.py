# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `HostTool` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.hub_scope import HubScope


@runtime_checkable
class HostToolInterface(Protocol):
    @property
    def session_scope(self) -> HubScope:
        """The scope a session's mode must hold (`acp/modes.py::AcpModes.admits`)."""
        ...

    def mcp_definition(self) -> dict[str, Any]: ...
