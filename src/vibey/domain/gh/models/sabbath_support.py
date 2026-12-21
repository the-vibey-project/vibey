# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class SabbathSupport:
    """The Sabbath window, computed from where the operator stands (sub-doctrine 8.i).

    8.i: "from sundown Friday to sundown Saturday, nothing in this family writes, merges, tests,
    or ships code". Sundown is astronomical, so this module computes it: the NOAA solar-position
    algorithm (the Global Monitoring Laboratory's solar calculator, after Meeus, *Astronomical
    Algorithms*), with the standard "official" zenith of 90.833 degrees -- the geometric horizon
    plus 34' of atmospheric refraction and the sun's 16' semi-diameter.

    Everything here is pure: no clock, no file, no network, no time-zone database. The caller
    passes the instant to judge and a `tzinfo` for the operator's civil day; building that
    `tzinfo` (from an IANA name) is the configuration's job. So `vibey.domain.engine` can import this
    module unchanged -- `vibey-gh` declares no dependencies, which is what makes it importable
    there (CLAUDE.md, "`domain/` stays pure") -- and there is exactly one implementation of the
    window in the family.

    The formula, per civil date (y, m, d) at longitude L (east positive) and latitude phi:

        JD  = Julian day of 0h UT on that date;  T = (JD - 2451545) / 36525
        L0  = 280.46646 + T(36000.76983 + 0.0003032 T)            mean longitude
        M   = 357.52911 + T(35999.05029 - 0.0001537 T)            mean anomaly
        e   = 0.016708634 - T(0.000042037 + 0.0000001267 T)       orbital eccentricity
        C   = sin M (1.914602 - T(0.004817 + 0.000014 T))
              + sin 2M (0.019993 - 0.000101 T) + sin 3M (0.000289)  equation of centre
        lam = L0 + C - 0.00569 - 0.00478 sin(125.04 - 1934.136 T)  apparent longitude
        eps = 23 deg 26' (21.448 - T(46.815 + T(0.00059 - 0.001813 T)))"
              + 0.00256 cos(125.04 - 1934.136 T)                    corrected obliquity
        dec = asin(sin eps sin lam)                                 declination
        y   = tan^2(eps / 2)
        EoT = 4 deg(y sin 2L0 - 2e sin M + 4ey sin M cos 2L0
                    - y^2/2 sin 4L0 - 5e^2/4 sin 2M)                equation of time, minutes
        H   = acos(cos 90.833 / (cos phi cos dec) - tan phi tan dec)  hour angle at sunset
        sunset (minutes after 0h UT) = 720 - 4 (L - H) - EoT

    evaluated twice, the second time with T taken at the first estimate, as NOAA's calculator
    does. When the acos argument leaves [-1, 1] the sun does not set that day (polar day or
    night): the window then uses the declared fallback times and says so -- never silently.
    """

    OFFICIAL_ZENITH = 90.833

    _FRIDAY = 4

    _SATURDAY = 5
