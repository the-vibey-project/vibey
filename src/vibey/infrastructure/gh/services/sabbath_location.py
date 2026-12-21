# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.sabbath_location_interface import (
    SabbathLocationInterface,
)


class SabbathLocation(SabbathLocationInterface):
    """Where this machine stands, for the Sabbath window (sub-doctrines 8.i, 8.j, 10.f).

    The window is fitted to the host it runs on, never to one operator's home: sundown moves
    with the machine. The location is resolved per host, in order, and every answer carries its
    source and its accuracy so a window computed from it can say what it rests on (10.f):

    1. **An explicit override** -- `latitude`/`longitude` in a local, never-committed file
       (`[sabbath] local_config`) or the `VIBEY_SABBATH_LATITUDE`/`_LONGITUDE` environment.
    2. **The operating system's location service**, where one is installed and permitted:
       macOS CoreLocation through the small `CoreLocationCLI` helper, Linux GeoClue through its
       `where-am-i` agent. Both are absent unless installed, and absence is not an error.
    3. **The host's IANA time zone mapped to its reference city** from the system's own
       `zone1970.tab` (or `zone.tab`) -- no network. It can be tens of minutes off
       (America/New_York is New York City), so it is marked *coarse*, and the window widens by
       a declared margin (`coarse_margin_minutes`, default 90) toward rest.

    There is no IP geolocation (8.a: sovereignty). A resolution is cached for a week and
    dropped at once when the host's zone changes (8.j: fitted to the iron).
    """

    Runner = Callable[[Sequence[str]], tuple[int, str]]

    ZONE_TABLES = (
        Path("/usr/share/zoneinfo/zone1970.tab"),
        Path("/usr/share/zoneinfo/zone.tab"),
        Path("/var/db/timezone/zoneinfo/zone1970.tab"),
    )

    GEOCLUE_AGENTS = (
        Path("/usr/libexec/geoclue-2.0/demos/where-am-i"),
        Path("/usr/lib/geoclue-2.0/demos/where-am-i"),
    )

    _WEEK_SECONDS = 7 * 24 * 3600

    @staticmethod
    def _run(argv: Sequence[str]) -> tuple[int, str]:
        """Run a location helper; a helper that hangs or cannot start is simply absent."""
        try:
            # Never the caller's stdin: under `vibey acp` it carries the editor's protocol.
            done = subprocess.run(
                list(argv),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return 127, ""
        return done.returncode, done.stdout

    @staticmethod
    def host_zone(environ: Mapping[str, str] | None = None, localtime: Path | None = None) -> str:
        """The host's IANA zone name: `$TZ`, else the target of `/etc/localtime`, else ''."""
        env = os.environ if environ is None else environ
        declared = env.get("TZ", "").lstrip(":")
        if declared and "/" in declared:
            return declared
        link = Path("/etc/localtime") if localtime is None else localtime
        target = str(link.resolve())
        marker = "zoneinfo/"
        return target.split(marker, 1)[1] if marker in target else ""
