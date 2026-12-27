# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
from collections.abc import Callable, Sequence
from dataclasses import asdict
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.location_resolver_interface import (
    LocationResolverInterface,
)
from vibey.infrastructure.gh.services.interfaces.location_source_interface import (
    LocationSourceInterface,
)
from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
    ResolvedLocationInterface,
)
from vibey.infrastructure.gh.services.resolved_location import ResolvedLocation
from vibey.infrastructure.gh.services.sabbath_location import SabbathLocation


class LocationResolver(LocationResolverInterface):
    """Tries each source in order and caches the answer for a week, per zone."""

    def __init__(
        self,
        sources: Sequence[LocationSourceInterface],
        *,
        zone: str,
        clock: Callable[[], float],
        cache: Path | None = None,
    ) -> None:
        self._sources = sources
        self._zone = zone
        self._clock = clock
        self._cache = cache

    def _cached(self) -> ResolvedLocationInterface | None:
        if self._cache is None:
            return None
        try:
            body = json.loads(self._cache.read_text(encoding="utf-8"))
            if (
                body["zone"] != self._zone
                or self._clock() - float(body["at"]) > SabbathLocation._WEEK_SECONDS
            ):
                return None
            fields = body["location"]
            return ResolvedLocation(
                float(fields["latitude"]),
                float(fields["longitude"]),
                str(fields["source"]),
                float(fields["accuracy_km"]),
                bool(fields["coarse"]),
            )
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _store(self, location: ResolvedLocation) -> None:
        if self._cache is None:
            return
        body = {"at": self._clock(), "zone": self._zone, "location": asdict(location)}
        try:
            self._cache.parent.mkdir(parents=True, exist_ok=True)
            partial = self._cache.with_name(f".{self._cache.name}.partial")
            partial.write_text(json.dumps(body) + "\n", encoding="utf-8")
            os.replace(partial, self._cache)
        except OSError:
            return

    def resolve(self, *, refresh: bool = False) -> ResolvedLocationInterface | None:
        """The first source that answers, or None when none does. An override is never
        cached: it is read fresh, so editing it takes effect on the next beat."""
        first = self._sources[0].locate() if self._sources else None
        if first is not None:
            return first
        if not refresh:
            cached = self._cached()
            if cached is not None:
                return cached
        for source in self._sources[1:]:
            found = source.locate()
            if found is not None:
                if isinstance(found, ResolvedLocation):
                    self._store(found)
                return found
        return None
