# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OpenStackCliSubprocessExecutor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.command_result import CommandResult
    from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
        ChildEnvironmentInterface,
    )


@runtime_checkable
class OpenStackCliSubprocessExecutorInterface(Protocol):
    @property
    def environment(self) -> ChildEnvironmentInterface: ...

    async def execute(self, argv: tuple[str, ...]) -> CommandResult: ...
