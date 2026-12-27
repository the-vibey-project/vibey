# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The built surfaces, asked for by name."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.surface_name import SurfaceName


@runtime_checkable
class DirectSurfacesInterface(Protocol):
    def get(self, surface: SurfaceName) -> object:
        """The port built for ``surface``."""
        ...
