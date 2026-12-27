# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A surface lane's broker objects."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class SurfaceLaneTopologyInterface(Protocol):
    def write_arguments(self, surface: SurfaceName) -> dict[str, object]:
        """The arguments of the queue for operations that change something."""
        ...

    def read_arguments(self, surface: SurfaceName) -> dict[str, object]:
        """The arguments of the queue for reads."""
        ...

    def dead_arguments(self) -> dict[str, object]:
        """The arguments of a dead-letter queue."""
        ...

    async def declare(self, surface: SurfaceName) -> None:
        """Declare the surface's exchanges, queues and bindings, once per instance."""
        ...
