# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType

from vibey.domain.engine.models.residency import Residency
from vibey.domain.engine.services.interfaces.seat_slug_interface import SeatSlugInterface


class SeatSlug(SeatSlugInterface):
    """Utilities for normalising and validating seat names.

    No state – all methods are pure.
    """

    def of(self, name: str) -> str:
        slug = Residency._OUTSIDE_SLUG.sub("-", name.lower())
        if not slug:
            raise ValueError(f"seat name {name!r} is empty")
        if slug in Residency.RESERVED_SEATS:
            raise ValueError(f"seat name {name!r} slugs to {slug!r}, which is reserved")
        return slug

    def of_paid(self, engine_id: str, model: str | None = None) -> str:
        return engine_id if model is None else f"{engine_id}.{self.of(model)}"

    def unique(self, names: Sequence[str]) -> Mapping[str, str]:
        seats: dict[str, str] = {}
        for name in names:
            slug = self.of(name)
            if slug in seats:
                raise ValueError(f"seats {slug} and {slug} share the slug {slug}")
            seats[slug] = name
        return MappingProxyType(seats)
