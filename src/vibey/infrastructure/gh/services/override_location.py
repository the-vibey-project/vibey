# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.services.interfaces.location_source_interface import (
    LocationSourceInterface,
)
from vibey.infrastructure.gh.services.interfaces.override_location_interface import (
    OverrideLocationInterface,
)
from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
    ResolvedLocationInterface,
)
from vibey.infrastructure.gh.services.resolved_location import ResolvedLocation


class OverrideLocation(OverrideLocationInterface, LocationSourceInterface):
    """The operator's explicit coordinates, from a local file or the environment."""

    def __init__(self, latitude: float | None, longitude: float | None) -> None:
        self._lat = latitude
        self._lon = longitude

    def locate(self) -> ResolvedLocationInterface | None:
        if self._lat is None or self._lon is None:
            return None
        return ResolvedLocation(self._lat, self._lon, "configured override", 0.0, False)
