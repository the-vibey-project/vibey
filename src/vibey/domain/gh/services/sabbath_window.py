# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta, timezone, tzinfo

from vibey.domain.gh.models.sabbath_support import SabbathSupport
from vibey.domain.gh.services.interfaces.rest_window_interface import RestWindowInterface
from vibey.domain.gh.services.interfaces.sabbath_window_interface import SabbathWindowInterface
from vibey.domain.gh.services.interfaces.sunset_calculator_interface import (
    SunsetCalculatorInterface,
)
from vibey.domain.gh.services.rest_window import RestWindow
from vibey.domain.gh.services.sunset_calculator import SunsetCalculator


class SabbathWindow(SabbathWindowInterface):
    """Decides whether 8.i holds a given instant, and when the rest ends.

    `zone` is the operator's civil zone: it decides which calendar day is Friday and
    anchors the fallback times. With no `zone`, local mean solar time at `longitude` is
    used (UTC plus four minutes per degree east). `latitude`/`longitude` of None mean the
    location is not configured: every window is the declared fallback, and `configured`
    is False so a doctor can say so out loud. `margin` widens every window toward rest,
    opening earlier and resuming later; it can never narrow one.
    """

    def __init__(
        self,
        *,
        latitude: float | None,
        longitude: float | None,
        zone: tzinfo | None = None,
        margin: timedelta = timedelta(0),
        fallback_opens: time = time(14, 0),
        fallback_closes: time = time(23, 0),
        enabled: bool = True,
        calculator: SunsetCalculatorInterface | None = None,
        location: str = "",
    ) -> None:
        if (latitude is None) != (longitude is None):
            raise ValueError("sabbath: latitude and longitude are set together or not at all")
        if latitude is not None and not -90.0 <= latitude <= 90.0:
            raise ValueError("sabbath.latitude must be between -90 and 90")
        if longitude is not None and not -180.0 <= longitude <= 180.0:
            raise ValueError("sabbath.longitude must be between -180 and 180")
        if margin < timedelta(0):
            raise ValueError("sabbath.offset_minutes must not be negative: it widens toward rest")
        if zone is None:
            solar = timedelta(minutes=round((longitude or 0.0) * 4))
            zone = timezone(solar, "local mean solar time")
        self._lat = latitude
        self._lon = longitude
        self._zone = zone
        self._margin = margin
        self._opens = fallback_opens
        self._closes = fallback_closes
        self._enabled = enabled
        self._calc = calculator if calculator is not None else SunsetCalculator()
        self._location = location

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def configured(self) -> bool:
        """Whether sundown is computed from a location rather than declared."""
        return self._lat is not None

    def _edge(self, day: date, fallback: time) -> tuple[datetime, str | None]:
        """Sundown on `day`, or the declared fallback and the reason it was used."""
        if self._lat is None or self._lon is None:
            reason = "no [sabbath] latitude/longitude configured"
        else:
            sunset = self._calc.sunset(day, self._lat, self._lon)
            if sunset is not None:
                # Where the zone's offset and the longitude disagree by half a day or more
                # (Kiritimati, Samoa), the sunset anchored on this date's 0h UT falls on the
                # neighbouring civil day: re-anchor one day the other way.
                shift = (sunset.astimezone(self._zone).date() - day).days
                if shift:
                    moved = self._calc.sunset(day - timedelta(days=shift), self._lat, self._lon)
                    sunset = moved if moved is not None else sunset
                return sunset, None
            reason = f"the sun does not set on {day.isoformat()} at this latitude"
        return datetime.combine(day, fallback, tzinfo=self._zone).astimezone(UTC), reason

    def window_for(self, friday: date) -> RestWindow:
        """The window that opens on `friday` (which must be a Friday)."""
        if friday.weekday() != SabbathSupport._FRIDAY:
            raise ValueError(f"{friday.isoformat()} is not a Friday")
        opened, why_open = self._edge(friday, self._opens)
        resumes, why_close = self._edge(friday + timedelta(days=1), self._closes)
        reasons = [reason for reason in (why_open, why_close) if reason]
        basis = (
            "declared fallback times: " + "; ".join(reasons)
            if reasons
            else "computed sundown (NOAA, zenith 90.833)"
        )
        if self._location:
            basis = f"{basis}; location: {self._location}"
        if self._margin:
            basis = f"{basis}; widened {int(self._margin.total_seconds() // 60)} min toward rest"
        return RestWindow(
            opened=(opened - self._margin).astimezone(self._zone),
            resumes=(resumes + self._margin).astimezone(self._zone),
            computed=not reasons,
            basis=basis,
        )

    def _friday_on_or_before(self, at: datetime) -> date:
        local = at.astimezone(self._zone).date()
        return local - timedelta(days=(local.weekday() - SabbathSupport._FRIDAY) % 7)

    def hold(self, at: datetime) -> RestWindowInterface | None:
        """The window holding `at`, or None when the caller may proceed."""
        if at.tzinfo is None:
            raise ValueError("sabbath: the instant to judge must be timezone-aware")
        if not self._enabled:
            return None
        friday = self._friday_on_or_before(at)
        # A margin can pull Friday's window open before Friday's own sundown, or push
        # Saturday's close past midnight into Sunday, so the windows either side are asked too.
        for candidate in (friday, friday - timedelta(days=7), friday + timedelta(days=7)):
            window = self.window_for(candidate)
            if window.contains(at):
                return window
        return None

    def is_resting(self, at: datetime) -> bool:
        return self.hold(at) is not None

    def next_resume(self, at: datetime) -> datetime:
        """The Saturday sundown ending the window that holds `at`, or -- when none does --
        the one ending the next window to open."""
        held = self.hold(at)
        if held is not None:
            return held.resumes
        friday = self._friday_on_or_before(at)
        window = self.window_for(friday)
        if window.resumes <= at:
            window = self.window_for(friday + timedelta(days=7))
        return window.resumes
