# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The caller's side of a surface lane."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class SurfaceLaneClientInterface(Protocol):
    async def call(
        self,
        surface: SurfaceName,
        operation: str,
        arguments: Mapping[str, object],
        *,
        idempotency_key: str | None = None,
    ) -> object:
        """Put one operation on its surface's queue and return what it answered."""
        ...

    async def ping(self, surface: SurfaceName) -> Mapping[str, object]:
        """Ask the surface's lane whether it is there."""
        ...

    async def close(self) -> None:
        """Stop waiting for replies."""
        ...
