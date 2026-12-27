# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ImpactWiring` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.command_result import CommandResult
    from vibey.infrastructure.gh.services.interfaces.command_runner_interface import (
        CommandRunnerInterface,
    )


@runtime_checkable
class ImpactWiringInterface(Protocol):
    @classmethod
    def at(
        cls,
        root: Path,
        *,
        config_file: Path | None = ...,
        runner: CommandRunnerInterface | None = ...,
    ) -> ImpactWiringInterface:
        """Raises `ValueError` when the policy file is malformed."""
        ...

    @staticmethod
    def tail(done: CommandResult) -> str:
        """The end of a command's output: enough to see why it stopped, never a flood."""
        ...
