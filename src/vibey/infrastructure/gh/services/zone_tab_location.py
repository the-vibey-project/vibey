# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.location_source_interface import (
    LocationSourceInterface,
)
from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
    ResolvedLocationInterface,
)
from vibey.infrastructure.gh.services.interfaces.zone_tab_location_interface import (
    ZoneTabLocationInterface,
)
from vibey.infrastructure.gh.services.resolved_location import ResolvedLocation
from vibey.infrastructure.gh.services.sabbath_location import SabbathLocation


class ZoneTabLocation(ZoneTabLocationInterface, LocationSourceInterface):
    """The reference city of the host's IANA zone, from the system zone table. Coarse."""

    _COORD = re.compile(r"([+-])(\d{2})(\d{2})(\d{2})?([+-])(\d{3})(\d{2})(\d{2})?")

    def __init__(self, zone: str, tables: Sequence[Path] = SabbathLocation.ZONE_TABLES) -> None:
        self._zone = zone
        self._tables = tables

    @classmethod
    def parse(cls, coordinates: str) -> tuple[float, float] | None:
        """ISO 6709 `+DDMM[SS]+DDDMM[SS]` as decimal degrees."""
        match = cls._COORD.fullmatch(coordinates)
        if match is None:
            return None
        s1, d1, m1, x1, s2, d2, m2, x2 = match.groups()
        lat = int(d1) + int(m1) / 60 + int(x1 or 0) / 3600
        lon = int(d2) + int(m2) / 60 + int(x2 or 0) / 3600
        return (-lat if s1 == "-" else lat, -lon if s2 == "-" else lon)

    def locate(self) -> ResolvedLocationInterface | None:
        if not self._zone:
            return None
        for table in self._tables:
            try:
                lines = table.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            for line in lines:
                fields = line.split("\t")
                if line.startswith("#") or len(fields) < 3 or fields[2] != self._zone:
                    continue
                point = self.parse(fields[1])
                if point is not None:
                    source = f"time zone {self._zone} reference city ({table.name})"
                    return ResolvedLocation(point[0], point[1], source, 500.0, True)
        return None
