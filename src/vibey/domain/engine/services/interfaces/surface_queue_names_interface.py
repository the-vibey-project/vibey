# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the surface lanes' broker names.

Mirrors `vibey/domain/surface_names.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class SurfaceQueueNamesInterface(Protocol):
    """Every exchange, queue and routing key of the surface lanes, under one prefix."""

    def prefix(self) -> str:
        """The `[bus] prefix` the names are built under."""
        ...

    def request_exchange(self) -> str:
        """The topic exchange requests are published to."""
        ...

    def dead_exchange(self) -> str:
        """The direct exchange dead letters go to."""
        ...

    def write_queue(self, surface: SurfaceName) -> str:
        """The surface's queue for operations that change something."""
        ...

    def read_queue(self, surface: SurfaceName) -> str:
        """The surface's queue for read operations."""
        ...

    def dead_queue(self, surface: SurfaceName) -> str:
        """The surface's dead-letter queue."""
        ...

    def lock_queue(self, surface: SurfaceName) -> str:
        """The surface's single-consumer lock queue."""
        ...

    def write_key(self, surface: SurfaceName) -> str:
        """The routing key for the surface's write queue."""
        ...

    def read_key(self, surface: SurfaceName) -> str:
        """The routing key for the surface's read queue."""
        ...
