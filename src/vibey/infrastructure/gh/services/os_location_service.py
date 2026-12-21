# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import shutil
from collections.abc import Callable, Sequence
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.location_source_interface import (
    LocationSourceInterface,
)
from vibey.infrastructure.gh.services.interfaces.os_location_service_interface import (
    OsLocationServiceInterface,
)
from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
    ResolvedLocationInterface,
)
from vibey.infrastructure.gh.services.resolved_location import ResolvedLocation
from vibey.infrastructure.gh.services.sabbath_location import SabbathLocation


class OsLocationService(OsLocationServiceInterface, LocationSourceInterface):
    """macOS CoreLocation or Linux GeoClue, through their command-line helpers."""

    _NUMBER = r"(-?\d+(?:\.\d+)?)"

    def __init__(
        self,
        *,
        platform: str,
        which: Callable[[str], str | None] = shutil.which,
        run: SabbathLocation.Runner = SabbathLocation._run,
        geoclue_agents: Sequence[Path] = SabbathLocation.GEOCLUE_AGENTS,
    ) -> None:
        self._platform = platform
        self._which = which
        self._run = run
        self._agents = geoclue_agents

    def _core_location(self) -> ResolvedLocationInterface | None:
        helper = self._which("CoreLocationCLI")
        if helper is None:
            return None
        code, out = self._run((helper, "-once", "-format", "%latitude %longitude %h_accuracy"))
        match = re.fullmatch(rf"\s*{self._NUMBER}\s+{self._NUMBER}\s+{self._NUMBER}\s*", out)
        if code != 0 or match is None:
            return None
        lat, lon, metres = (float(part) for part in match.groups())
        return ResolvedLocation(lat, lon, "macOS CoreLocation", round(metres / 1000, 3), False)

    def _geoclue(self) -> ResolvedLocationInterface | None:
        helper = next((path for path in self._agents if path.is_file()), None)
        if helper is None:
            return None
        code, out = self._run((str(helper), "-t", "10"))
        lat = re.search(rf"Latitude:\s*{self._NUMBER}", out)
        lon = re.search(rf"Longitude:\s*{self._NUMBER}", out)
        acc = re.search(rf"Accuracy:\s*{self._NUMBER}", out)
        if code != 0 or lat is None or lon is None:
            return None
        metres = float(acc.group(1)) if acc else 10000.0
        return ResolvedLocation(
            float(lat.group(1)), float(lon.group(1)), "GeoClue", round(metres / 1000, 3), False
        )

    def locate(self) -> ResolvedLocationInterface | None:
        if self._platform == "darwin":
            return self._core_location()
        if self._platform.startswith("linux"):
            return self._geoclue()
        return None
