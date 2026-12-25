# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A lane answer that must be bytes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class SurfaceBytesAnswerInterface(Protocol):
    def of(self, surface: SurfaceName, operation: str, result: object) -> bytes:
        """``result`` when it is bytes; a `RuntimeError` naming the operation when not."""
        ...
