# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ADR-0046 §6's worktree fence on the shared volume.

The lock is made with `link()`, so it exists already holding its content and no racing
reader sees an empty one. The fence writes only inside `<cwd>/.vibey/`, plus one stop file
in a superseded holder's inbox under the same `cwd`.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import structlog

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.models.fence_decision import FenceDecision
from vibey.infrastructure.engine.models.fence_holder import FenceHolder
from vibey.infrastructure.engine.models.fence_outcome import FenceOutcome
from vibey.infrastructure.engine.repositories.interfaces.worktree_fence_interface import (
    WorktreeFenceInterface,
)
from vibey.infrastructure.engine.services.contained_files import ContainedFiles
from vibey.infrastructure.engine.services.run_inbox import RunInbox


class WorktreeFence(WorktreeFenceInterface):
    """`<cwd>/.vibey/run.lock`, and a high-water attempt per supersede key."""

    LOCK = "run.lock"
    MARKS = "supersede.json"
    MARKS_LOCK = "supersede.lock"

    def __init__(
        self,
        *,
        stale_after: timedelta,
        clock: ClockInterface,
        logger: LoggerInterface | None = None,
    ) -> None:
        self._stale_after = stale_after
        self._clock = clock
        self._log: LoggerInterface = (
            logger if logger is not None else structlog.get_logger(__name__)
        )

    def acquire(self, cwd: Path, holder: FenceHolder) -> FenceDecision:
        directory = cwd / ".vibey"
        directory.mkdir(parents=True, exist_ok=True)
        if self._below_high_water(directory, holder):
            return FenceDecision(FenceOutcome.SUPERSEDED)
        return self._take(directory, holder, may_break=True)

    def release(self, cwd: Path, run_id: UUID) -> bool:
        lock = cwd / ".vibey" / self.LOCK
        existing = self._read_holder(lock)
        if existing is None or existing.run_id != run_id:
            return False
        lock.unlink(missing_ok=True)
        return True

    def high_water(self, cwd: Path, key: str) -> int | None:
        return self._read_marks(cwd / ".vibey" / self.MARKS).get(key)

    def _below_high_water(self, directory: Path, holder: FenceHolder) -> bool:
        if holder.key is None:
            return False
        descriptor = os.open(directory / self.MARKS_LOCK, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            path = directory / self.MARKS
            marks = self._read_marks(path)
            high = marks.get(holder.key)
            if high is not None and holder.attempt < high:
                return True
            # Raised before the run lock is taken: an orphan's later redelivery is
            # SUPERSEDED.
            marks[holder.key] = holder.attempt
            self._write_marks(path, marks)
            return False
        finally:
            os.close(descriptor)

    def _take(self, directory: Path, holder: FenceHolder, *, may_break: bool) -> FenceDecision:
        lock = directory / self.LOCK
        if self._claim(lock, holder):
            return FenceDecision(FenceOutcome.ACQUIRED, broke_stale=not may_break)
        existing = self._read_holder(lock)
        if existing is not None and existing.run_id == holder.run_id:
            return FenceDecision(FenceOutcome.ACQUIRED)  # a redelivery of the holding run
        if may_break and (
            existing is None or self._clock.now() > existing.deadline_at + self._stale_after
        ):
            self._break(lock, existing)
            return self._take(directory, holder, may_break=False)
        if (
            existing is not None
            and holder.key is not None
            and existing.key == holder.key
            and existing.attempt < holder.attempt
        ):
            self._stop(directory.parent, existing)
            return FenceDecision(FenceOutcome.BUSY_SUPERSEDING, holder_run_id=existing.run_id)
        return FenceDecision(
            FenceOutcome.BUSY, holder_run_id=None if existing is None else existing.run_id
        )

    def _stop(self, cwd: Path, holder: FenceHolder) -> None:
        """Ask the holder to stop through its own inbox, which works from either loop."""
        if holder.run_dir is None:
            return
        try:
            # ContainedFiles refuses a path outside the worktree and any symlink in it, so a
            # tampered lock cannot make this write anywhere else.
            RunInbox(
                Path(holder.run_dir),
                files=ContainedFiles(cwd),
                engine_id=EngineId(holder.engine_id),
            ).write_stop()
        except (OSError, ValueError) as exc:
            self._log.warning(
                "worktree_supersede_stop_refused",
                holder_run_id=str(holder.run_id),
                error=str(exc),
            )

    def _claim(self, lock: Path, holder: FenceHolder) -> bool:
        temp = lock.with_name(f"{lock.name}.{holder.run_id}.{uuid4().hex}.tmp")
        descriptor = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(self._encode(holder), sort_keys=True))
        try:
            os.link(temp, lock)
        except FileExistsError:
            return False
        finally:
            temp.unlink()
        return True

    @staticmethod
    def _encode(holder: FenceHolder) -> dict[str, object]:
        return {
            "run_id": str(holder.run_id),
            "key": holder.key,
            "attempt": holder.attempt,
            "loop_id": holder.loop_id,
            "engine_id": holder.engine_id,
            "instance": holder.instance,
            "run_dir": holder.run_dir,
            "started_at": holder.started_at.isoformat(),
            "deadline_at": holder.deadline_at.isoformat(),
        }

    @staticmethod
    def _read_holder(lock: Path) -> FenceHolder | None:
        try:
            raw = json.loads(lock.read_text(encoding="utf-8"))
            return FenceHolder(
                run_id=UUID(raw["run_id"]),
                key=raw["key"],
                attempt=int(raw["attempt"]),
                loop_id=str(raw["loop_id"]),
                engine_id=str(raw["engine_id"]),
                instance=str(raw["instance"]),
                run_dir=raw["run_dir"],
                started_at=datetime.fromisoformat(raw["started_at"]),
                deadline_at=datetime.fromisoformat(raw["deadline_at"]),
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    def _break(self, lock: Path, existing: FenceHolder | None) -> None:
        """Rename the lock aside: its evidence is never deleted."""
        stamp = self._clock.now().astimezone(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        aside = lock.with_name(f"{lock.name}.stale-{stamp}-{uuid4().hex[:8]}")
        with contextlib.suppress(FileNotFoundError):
            lock.rename(aside)
        self._log.warning(
            "worktree_lock_stale_broken",
            cwd=str(lock.parent.parent),
            holder_run_id=None if existing is None else str(existing.run_id),
            renamed_to=str(aside),
        )

    def _read_marks(self, path: Path) -> dict[str, int]:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("marks are not an object")
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            self._log.warning("worktree_supersede_marks_unreadable", path=str(path))
            return {}
        return {str(key): value for key, value in raw.items() if type(value) is int}

    @staticmethod
    def _write_marks(path: Path, marks: Mapping[str, int]) -> None:
        temp = path.with_name(f"{path.name}.{uuid4().hex}.tmp")
        temp.write_text(json.dumps(dict(marks), sort_keys=True), encoding="utf-8")
        os.replace(temp, path)
