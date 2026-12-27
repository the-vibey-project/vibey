# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from vibey.domain.codexloop.services.interfaces.headroom_interface import HeadroomInterface


@dataclass(frozen=True, slots=True)
class Headroom(HeadroomInterface):
    """One dimension's remaining capacity, normalised to [0.0, 1.0].

    ``fraction is None`` means UNKNOWN and never 0.0 -- conflating "we cannot
    see it" with "there is none left" is exactly how a healthy run gets
    stopped for no reason.
    """

    fraction: float | None
    source: str
    as_of: datetime | None = None
    resets_at: datetime | None = None

    @property
    def known(self) -> bool:
        return self.fraction is not None

    def staled(self, *, now: datetime, max_staleness: timedelta) -> Headroom:
        """F2: past its shelf life a reading becomes unknown, not stale."""
        from vibey.domain.codexloop.services.forecast_support import ForecastSupport

        if self.as_of is None or self.fraction is None:
            return self
        if now - self.as_of > max_staleness:
            return Headroom(ForecastSupport.UNKNOWN, self.source, self.as_of, self.resets_at)
        return self
