# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
        ResolvedLocationInterface,
    )


class LocationSourceInterface(Protocol):
    """One way of finding the host: an override, an OS service, or the zone table."""

    def locate(self) -> ResolvedLocationInterface | None:
        """The place, or None when this source is absent or cannot answer. Never raises."""
        ...
