# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `OciContainerExecutor` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.container_config import ContainerConfig
    from vibey.infrastructure.engine.models.container_result import ContainerResult
    from vibey.infrastructure.engine.services.interfaces.executable_locator_interface import (
        ExecutableLocatorInterface,
    )


@runtime_checkable
class OciContainerExecutorInterface(Protocol):
    @staticmethod
    def detect_runtime(locator: ExecutableLocatorInterface | None = None) -> str:
        """`docker` if it is on PATH, else `podman`, else `docker` (so the error names it)."""
        ...

    def is_available(self) -> bool: ...

    def build_argv(self, config: ContainerConfig, inner_command: Sequence[str]) -> list[str]: ...

    async def run(
        self, config: ContainerConfig, inner_command: Sequence[str], timeout_seconds: float = ...
    ) -> ContainerResult: ...
