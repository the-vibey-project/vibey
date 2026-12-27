# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Sabbath as this host keeps it: the window built for this machine, the lanes that
rest in it, and what re-arms when it ends (sub-doctrine 8.i; vibey ADR-0070).

`vibey.domain.gh.models.sabbath_support` is the pure computation; this is where it meets the machine -- the
host's zone, its location (`vibey.infrastructure.gh.services.sabbath_location`), the clock -- and where the
heartbeat's rest and resume are decided:

- **During the window** the heartbeat keeps beating but publishes nothing: it records
  "resting until <sundown Saturday>" so a liveness check reads rest, not death (10.f).
- **At the first beat after it**, the heartbeat re-arms: it re-fires the held merge train
  and promotion (`[sabbath] resume_dispatch`) and runs every lane registered as paused.
  Each lane's file is removed only after its resume command succeeds, so a beat that dies
  mid-resume re-runs it on the next beat (idempotent under replay).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from vibey.domain.gh.services.interfaces.rest_window_interface import RestWindowInterface
from vibey.domain.gh.services.sabbath_window import SabbathWindow
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.sabbath_config import SabbathConfig
from vibey.infrastructure.gh.services.git_hub_workflow_dispatch import GitHubWorkflowDispatch
from vibey.infrastructure.gh.services.interfaces.location_source_interface import (
    LocationSourceInterface,
)
from vibey.infrastructure.gh.services.interfaces.resolved_location_interface import (
    ResolvedLocationInterface,
)
from vibey.infrastructure.gh.services.interfaces.sabbath_guard_interface import (
    SabbathGuardInterface,
)
from vibey.infrastructure.gh.services.location_resolver import LocationResolver
from vibey.infrastructure.gh.services.os_location_service import OsLocationService
from vibey.infrastructure.gh.services.override_location import OverrideLocation
from vibey.infrastructure.gh.services.sabbath_location import SabbathLocation
from vibey.infrastructure.gh.services.zone_tab_location import ZoneTabLocation


class SabbathGuard(SabbathGuardInterface):
    """The window for this host, and the one question every writer asks of it."""

    Runner = Callable[[Sequence[str], str | None], tuple[int, str]]

    _LANE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")

    @staticmethod
    def _run(argv: Sequence[str], cwd: str | None) -> tuple[int, str]:
        try:
            done = subprocess.run(
                list(argv), cwd=cwd, capture_output=True, text=True, timeout=600, check=False
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return 127, str(exc)
        return done.returncode, (done.stdout + done.stderr).strip()

    @staticmethod
    def _clock_time(value: str) -> time:
        hours, minutes = value.split(":")
        return time(int(hours), int(minutes))

    def __init__(
        self,
        config: SabbathConfig,
        *,
        home: Path,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        environ: Mapping[str, str] | None = None,
        platform: str = sys.platform,
        os_service: LocationSourceInterface | None = None,
        zone_tables: Sequence[Path] | None = None,
    ) -> None:
        self._config = config
        self._home = home
        self._clock = clock
        self._environ = os.environ if environ is None else environ
        self._platform = platform
        self._os_service = os_service
        self._zone_tables = zone_tables
        self._location: ResolvedLocationInterface | None = None
        self._window: SabbathWindow | None = None

    def _expand(self, declared: str) -> Path:
        return Path(
            declared.replace("~", str(self._home), 1) if declared.startswith("~") else declared
        )

    def zone_name(self) -> str:
        return self._config.timezone or SabbathLocation.host_zone(self._environ)

    def _override(self) -> OverrideLocation:
        if self._config.latitude is not None and self._config.longitude is not None:
            return OverrideLocation(self._config.latitude, self._config.longitude)
        lat_env = self._environ.get("VIBEY_SABBATH_LATITUDE", "")
        lon_env = self._environ.get("VIBEY_SABBATH_LONGITUDE", "")
        if lat_env and lon_env:
            return OverrideLocation(float(lat_env), float(lon_env))
        path = self._expand(self._config.local_config)
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return OverrideLocation(None, None)
        section = data.get("sabbath", data)
        lat, lon = section.get("latitude"), section.get("longitude")
        if lat is None or lon is None:
            return OverrideLocation(None, None)
        return OverrideLocation(float(lat), float(lon))

    def location(self) -> ResolvedLocationInterface | None:
        """Where this host stands, from the first source that answers (see the module)."""
        if self._location is None:
            sources: list[LocationSourceInterface] = [self._override()]
            if self._config.location_service:
                sources.append(
                    self._os_service
                    if self._os_service is not None
                    else OsLocationService(platform=self._platform)
                )
            tables = self._zone_tables
            sources.append(
                ZoneTabLocation(self.zone_name())
                if tables is None
                else ZoneTabLocation(self.zone_name(), tables)
            )
            cache = self._expand(self._config.lanes_dir).parent / "sabbath-location.json"
            resolver = LocationResolver(
                sources,
                zone=self.zone_name(),
                clock=lambda: self._clock().timestamp(),
                cache=cache,
            )
            self._location = resolver.resolve()
        return self._location

    def window(self) -> SabbathWindow:
        if self._window is None:
            name = self.zone_name()
            try:
                zone = ZoneInfo(name) if name else None
            except (ZoneInfoNotFoundError, ValueError) as exc:
                raise ValueError(
                    f"sabbath.timezone {name!r} is not a zone this machine knows"
                ) from exc
            where = self.location()
            margin = self._config.offset_minutes
            if where is None or where.coarse:
                margin += self._config.coarse_margin_minutes
            self._window = SabbathWindow(
                latitude=None if where is None else where.latitude,
                longitude=None if where is None else where.longitude,
                zone=zone,
                margin=timedelta(minutes=margin),
                fallback_opens=SabbathGuard._clock_time(self._config.fallback_opens),
                fallback_closes=SabbathGuard._clock_time(self._config.fallback_closes),
                enabled=self._config.enabled,
                location="unresolved" if where is None else where.describe(),
            )
        return self._window

    def hold(self, at: datetime | None = None) -> RestWindowInterface | None:
        """The window holding `at` (the clock when omitted), or None to proceed."""
        return self.window().hold(self._clock() if at is None else at)

    def describe(self) -> list[str]:
        """What `vibey-gh sabbath status` and a doctor print."""
        window = self.window()
        where = self.location()
        now = self._clock()
        lines = [
            f"sabbath: {'enabled' if window.enabled else 'DISABLED by [sabbath] enabled = false'}",
            f"zone: {self.zone_name() or 'unresolved (local mean solar time)'}",
            f"location: {'unresolved -- declared fallback times apply' if where is None else where.describe()}",
        ]
        held = window.hold(now)
        if held is not None:
            lines.append(f"resting now: until {held.resumes.isoformat()} ({held.basis})")
        else:
            lines.append(f"next rest ends: {window.next_resume(now).isoformat()}")
        return lines

    @staticmethod
    def resume_dispatch(
        cfg: GhConfig, *, cwd: str | None, run: SabbathGuard.Runner = _run
    ) -> list[str]:
        """Re-fire the merge train and the promotion the window held. A module function because
        it is one `gh` call per workflow and holds no state of its own."""
        lines = []
        for workflow in (cfg.workflow_names.merge_train, cfg.workflow_names.promote):
            code, out = GitHubWorkflowDispatch(run).dispatch(workflow, cwd=cwd)
            verdict = (
                "dispatched"
                if code == 0
                else f"not dispatched ({out.splitlines()[-1] if out else code})"
            )
            lines.append(f"{workflow}: {verdict}")
        return lines
