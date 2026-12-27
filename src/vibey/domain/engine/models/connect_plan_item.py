# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from vibey.domain.engine.services.mcp_launch_command import McpLaunchCommand

if TYPE_CHECKING:
    from vibey.domain.engine.services.host_client_spec import HostClientSpec


@dataclass(frozen=True, slots=True)
class ConnectPlanItem:
    client: HostClientSpec
    target_path: str
    backup_path: str | None
    action: Literal["create", "update", "unchanged"]
    new_content: str
    launch: McpLaunchCommand
