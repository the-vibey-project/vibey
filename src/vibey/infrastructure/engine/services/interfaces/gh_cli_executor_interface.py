# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts behind the `gh` adapter `vibey -w` runs commands through.

Mirrors `vibey/infrastructure/workflows/gh_workflows.py` (ADR-0016, ADR-0085). Interfaces
declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.engine.services.interfaces.command_executor_interface import (
    CommandExecutorInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
        ChildEnvironmentInterface,
    )


@runtime_checkable
class GhCliExecutorInterface(CommandExecutorInterface, Protocol):
    """Runs one `gh` command with an environment built from its own declaration."""

    @property
    def environment(self) -> ChildEnvironmentInterface:
        """The builder for every `gh` child's environment."""
        ...
