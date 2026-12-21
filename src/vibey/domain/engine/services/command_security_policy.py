# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence

from vibey.domain.engine.models.destructive_command_blocked import DestructiveCommandBlocked
from vibey.domain.engine.services.command_guard import CommandGuard
from vibey.domain.engine.services.interfaces.command_security_policy_interface import (
    CommandSecurityPolicyInterface,
)


class CommandSecurityPolicy(CommandSecurityPolicyInterface):
    """Security policy enforcement for commands executed in engine/worktree contexts."""

    def __init__(self) -> None:
        pass

    def is_allowed(self, command: Sequence[str] | str) -> bool:
        return CommandGuard.scan_command(command) is None

    def check_command(self, command: Sequence[str] | str) -> None:
        match = CommandGuard.scan_command(command)
        if match is not None:
            raise DestructiveCommandBlocked(match)
