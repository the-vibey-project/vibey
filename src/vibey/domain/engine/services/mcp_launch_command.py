# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.mcp_launch_command_interface import (
    McpLaunchCommandInterface,
)


@dataclass(frozen=True, slots=True)
class McpLaunchCommand(McpLaunchCommandInterface):
    command: str
    args: tuple[str, ...]

    def display(self) -> str:
        return " ".join((self.command, *self.args))
