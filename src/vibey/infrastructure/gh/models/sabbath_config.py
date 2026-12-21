# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SabbathConfig:
    """Sub-doctrine 8.i, fitted to the machine it runs on (vibey ADR-0070).

    The window is sundown Friday to sundown Saturday wherever this host stands; see
    `vibey.domain.gh.models.sabbath_support` for the formula and `vibey.infrastructure.gh.services.sabbath_location` for how the host is
    found. Nothing here names a place: coordinates are per host and never committed, so
    they live in `local_config` (a TOML file with `latitude` and `longitude`) or the
    `VIBEY_SABBATH_LATITUDE`/`VIBEY_SABBATH_LONGITUDE` environment.

    `enabled` defaults to true: 8.i has no exception, and turning it off is a declared
    act, never a missing key. An unresolvable host is not "not the Sabbath": the window
    falls back to `fallback_opens`/`fallback_closes` in the host's zone, and says so.
    """

    enabled: bool = True
    # The IANA zone the civil day is read in; empty reads the host's own zone.
    timezone: str = ""
    local_config: str = "~/.config/vibey/sabbath.toml"
    # An explicit override for a caller holding a LOCAL, never-committed file -- the
    # operator's own vibey.toml. A committed file names no place.
    latitude: float | None = None
    longitude: float | None = None
    # Widens every window toward rest, both edges. Never narrows one.
    offset_minutes: int = 0
    # Extra widening when the location is only a time zone's reference city.
    coarse_margin_minutes: int = 90
    fallback_opens: str = "14:00"
    fallback_closes: str = "23:00"
    # Ask CoreLocation (macOS) or GeoClue (Linux) when their helpers are installed.
    location_service: bool = True
    # At the first beat after the window closes, re-fire the held merge train and promotion.
    resume_dispatch: bool = True
    # Where lanes register "paused for the Sabbath, resume with X" (one JSON file each).
    lanes_dir: str = "~/.local/state/vibey/sabbath-lanes"

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        for key in ("fallback_opens", "fallback_closes"):
            if InfrastructureGhConfig._WALL_CLOCK.fullmatch(getattr(self, key)) is None:
                raise ValueError(f"sabbath.{key} must be a 24-hour HH:MM wall clock")
        for key in ("offset_minutes", "coarse_margin_minutes"):
            if not 0 <= getattr(self, key) <= 240:
                raise ValueError(f"sabbath.{key} must be between 0 and 240")
        if self.timezone and InfrastructureGhConfig._IANA_ZONE.fullmatch(self.timezone) is None:
            raise ValueError("sabbath.timezone must be an IANA zone name such as Europe/London")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("sabbath.latitude and sabbath.longitude are set together")
        if self.latitude is not None and not -90 <= self.latitude <= 90:
            raise ValueError("sabbath.latitude must be between -90 and 90")
        if self.longitude is not None and not -180 <= self.longitude <= 180:
            raise ValueError("sabbath.longitude must be between -180 and 180")
