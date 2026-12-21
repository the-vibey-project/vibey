# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `CleanGitEnvSubprocessExecutor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.command_result import CommandResult


@runtime_checkable
class CleanGitEnvSubprocessExecutorInterface(Protocol):
    def neutralised(self, argv: tuple[str, ...]) -> tuple[str, ...]: ...

    async def execute(self, argv: tuple[str, ...]) -> CommandResult: ...
