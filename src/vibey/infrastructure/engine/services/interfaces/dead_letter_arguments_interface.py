# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The arguments a dead letter may keep."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.surface_request import SurfaceRequest


@runtime_checkable
class DeadLetterArgumentsInterface(Protocol):
    def of(self, request: SurfaceRequest) -> tuple[dict[str, object], bool]:
        """The request's arguments redacted, and whether it can be rebuilt from them."""
        ...
