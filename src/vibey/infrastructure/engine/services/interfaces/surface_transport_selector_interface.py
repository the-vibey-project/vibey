# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Chooses how every surface is reached."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.selected_surfaces import SelectedSurfaces


@runtime_checkable
class SurfaceTransportSelectorInterface(Protocol):
    def select(self) -> SelectedSurfaces:
        """The ports for the configured transport."""
        ...
