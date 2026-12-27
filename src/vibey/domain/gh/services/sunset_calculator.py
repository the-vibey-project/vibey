# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta

from vibey.domain.gh.models.sabbath_support import SabbathSupport
from vibey.domain.gh.services.interfaces.sunset_calculator_interface import (
    SunsetCalculatorInterface,
)


class SunsetCalculator(SunsetCalculatorInterface):
    """NOAA's sunset, to within a minute or two of the published tables at mid-latitudes."""

    def __init__(self, zenith: float = SabbathSupport.OFFICIAL_ZENITH) -> None:
        self._zenith = zenith

    @staticmethod
    def _julian_day(day: date) -> float:
        year, month = day.year, day.month
        if month <= 2:
            year -= 1
            month += 12
        century = year // 100
        correction = 2 - century + century // 4
        return (
            math.floor(365.25 * (year + 4716))
            + math.floor(30.6001 * (month + 1))
            + day.day
            + correction
            - 1524.5
        )

    def _minutes(self, t: float, latitude: float, longitude: float) -> float | None:
        """Sunset in minutes after 0h UT for the Julian century `t`, or None."""
        mean_long = (280.46646 + t * (36000.76983 + 0.0003032 * t)) % 360
        anomaly = math.radians(357.52911 + t * (35999.05029 - 0.0001537 * t))
        ecc = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
        centre = (
            math.sin(anomaly) * (1.914602 - t * (0.004817 + 0.000014 * t))
            + math.sin(2 * anomaly) * (0.019993 - 0.000101 * t)
            + math.sin(3 * anomaly) * 0.000289
        )
        omega = math.radians(125.04 - 1934.136 * t)
        apparent = math.radians(mean_long + centre - 0.00569 - 0.00478 * math.sin(omega))
        seconds = 21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))
        obliquity = math.radians(23 + (26 + seconds / 60) / 60 + 0.00256 * math.cos(omega))
        declination = math.asin(math.sin(obliquity) * math.sin(apparent))
        y = math.tan(obliquity / 2) ** 2
        l0 = math.radians(mean_long)
        eq_time = 4 * math.degrees(
            y * math.sin(2 * l0)
            - 2 * ecc * math.sin(anomaly)
            + 4 * ecc * y * math.sin(anomaly) * math.cos(2 * l0)
            - 0.5 * y * y * math.sin(4 * l0)
            - 1.25 * ecc * ecc * math.sin(2 * anomaly)
        )
        phi = math.radians(latitude)
        cos_h = math.cos(math.radians(self._zenith)) / (
            math.cos(phi) * math.cos(declination)
        ) - math.tan(phi) * math.tan(declination)
        if not -1.0 <= cos_h <= 1.0:
            return None
        hour_angle = math.degrees(math.acos(cos_h))
        return 720 - 4 * (longitude - hour_angle) - eq_time

    def sunset(self, day: date, latitude: float, longitude: float) -> datetime | None:
        """The UTC instant of sunset on civil date `day`, or None when the sun does not set."""
        jd = self._julian_day(day)
        first = self._minutes((jd - 2451545.0) / 36525.0, latitude, longitude)
        if first is None:
            return None
        second = self._minutes((jd + first / 1440.0 - 2451545.0) / 36525.0, latitude, longitude)
        minutes = first if second is None else second
        return datetime(day.year, day.month, day.day, tzinfo=UTC) + timedelta(minutes=minutes)
