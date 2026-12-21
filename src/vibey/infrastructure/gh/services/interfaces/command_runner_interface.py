# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.command_result import CommandResult


@runtime_checkable
class CommandRunnerInterface(Protocol):
    """Runs an argv, never a shell string, so a test never touches the real machine."""

    def run(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str] | None = ...
    ) -> CommandResult:
        """Run `argv` in `cwd`; `env` is added to the inherited environment."""
        ...
