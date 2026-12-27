# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.infrastructure.codexloop.models.rate_limits_updated import RateLimitsUpdated
from vibey.infrastructure.codexloop.services.interfaces.rollout_interface import RolloutInterface
from vibey.infrastructure.codexloop.services.jsonl_parser import JsonlParser


class Rollout(RolloutInterface):
    """Best-effort rollout-tail telemetry (confidence C, R5). Strictly read-only."""

    _DEFAULT_MAX_AGE = timedelta(minutes=10)

    @staticmethod
    def read_rollout_rate_limits(
        *,
        codex_home: Path | None = None,
        max_age: timedelta = _DEFAULT_MAX_AGE,
        now: datetime | None = None,
    ) -> PlanWindows | None:
        """Return the newest contained rollout snapshot, or ``None``. Never raises."""
        try:
            return Rollout._read(codex_home=codex_home, max_age=max_age, now=now)
        except Exception:
            return None

    @staticmethod
    def _read(
        *,
        codex_home: Path | None,
        max_age: timedelta,
        now: datetime | None,
    ) -> PlanWindows | None:
        home = Path.home() / ".codex" if codex_home is None else Path(codex_home)
        try:
            root = home.resolve()
        except OSError:
            return None
        if not root.is_dir():
            return None

        clock = now if now is not None else datetime.now(UTC)
        newest = Rollout._newest_contained_jsonl(root)
        if newest is None:
            return None
        if Rollout._is_stale(newest, now=clock, max_age=max_age):
            return None
        return Rollout._parse_file(newest, now=clock)

    @staticmethod
    def _newest_contained_jsonl(root: Path) -> Path | None:
        """Pick the newest ``*.jsonl`` under ``root`` without following dir symlinks."""
        newest: Path | None = None
        newest_mtime = float("-inf")
        try:
            for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
                # Do not descend into symlinked directories (os.walk still lists them).
                dirnames[:] = [name for name in dirnames if not Path(dirpath, name).is_symlink()]
                for name in filenames:
                    if not name.endswith(".jsonl"):
                        continue
                    path = Path(dirpath) / name
                    # File symlinks are allowed only when the target stays under root.
                    if not Rollout._contained(path, root):
                        continue
                    try:
                        target = path.resolve() if path.is_symlink() else path
                        if not target.is_file():
                            continue
                        mtime = target.stat().st_mtime
                    except OSError:  # pragma: no cover
                        continue
                    if mtime >= newest_mtime:
                        newest = target
                        newest_mtime = mtime
        except OSError:
            return None
        return newest

    @staticmethod
    def _contained(path: Path, root: Path) -> bool:
        try:
            resolved = path.resolve()
        except OSError:
            return False
        try:
            return resolved.is_relative_to(root)
        except ValueError:  # pragma: no cover
            return False

    @staticmethod
    def _is_stale(path: Path, *, now: datetime, max_age: timedelta) -> bool:
        try:
            mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
        except (OSError, OverflowError, ValueError):
            return True
        return now - mtime > max_age

    @staticmethod
    def _parse_file(path: Path, *, now: datetime) -> PlanWindows | None:
        parser = JsonlParser(now=now)
        last: PlanWindows | None = None
        found = False
        try:
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    event = parser.parse_line(line)
                    if isinstance(event, RateLimitsUpdated):
                        last = event.plan_windows
                        found = True
        except (OSError, UnicodeDecodeError):
            return None
        return last if found else None
