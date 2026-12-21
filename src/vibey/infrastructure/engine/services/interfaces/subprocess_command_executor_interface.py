# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SubprocessCommandExecutor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.host_packages_command_result import (
        HostPackagesCommandResult,
    )


@runtime_checkable
class SubprocessCommandExecutorInterface(Protocol):
    def run(self, argv: tuple[str, ...], *, timeout: float = ...) -> HostPackagesCommandResult: ...

    def which(self, name: str) -> str | None: ...
