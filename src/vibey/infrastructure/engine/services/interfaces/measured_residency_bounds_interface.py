# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.residency_bounds import ResidencyBounds


@runtime_checkable
class MeasuredResidencyBoundsInterface(Protocol):
    """A model's residency bounds, from its measured load and run times (8.g)."""

    async def bounds(self, model: str, defaults: ResidencyBounds) -> ResidencyBounds:
        """The bounds for `model`; `defaults` until there is enough evidence."""
        ...
