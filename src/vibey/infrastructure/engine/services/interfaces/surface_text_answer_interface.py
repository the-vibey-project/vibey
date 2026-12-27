# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A lane answer that must be text."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class SurfaceTextAnswerInterface(Protocol):
    def of(self, surface: SurfaceName, operation: str, result: object) -> str:
        """``result`` when it is text; a `RuntimeError` naming the operation when not."""
        ...

    def optional(self, surface: SurfaceName, operation: str, result: object) -> str | None:
        """As `of`, but an absent answer is also allowed and stays `None`."""
        ...
