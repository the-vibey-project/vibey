# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The machine's one test lock (sub-doctrine 8.e, ADR-0045 section 2, issue #450)."""

import asyncio
import fcntl
import json
import os
import tempfile
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.machine_lock_interface import (
    MachineLockInterface,
)
from vibey.infrastructure.engine.services.machine_lock_hold import MachineLockHold


class MachineLock(MachineLockInterface):
    """An exclusive `flock` on one file per machine, with a holder file naming who has it.

    The descriptor is meant to be handed to the run's child through `pass_fds`, so the lock is
    held until the last process of the run exits, even if the one that took it is killed. So a
    lock holder that finds an attempt recorded `running` knows its recorder is dead.
    """

    def __init__(self, path: Path, *, poll_seconds: float = 0.2) -> None:
        self._path = path
        self._holder_path = path.with_name(path.name + ".holder.json")
        self._poll_seconds = poll_seconds

    async def acquire(
        self, *, timeout_seconds: float, holder: Mapping[str, object]
    ) -> MachineLockHold | None:
        """The hold, or None when the lock stayed taken for `timeout_seconds` (0 is one try).

        An `OSError` opening the lock file propagates: the caller decides how to degrade.
        """
        self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(self._path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            start = time.monotonic()
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() - start >= timeout_seconds:
                        os.close(fd)
                        return None
                    await asyncio.sleep(self._poll_seconds)
            self._write_holder(holder)
        except BaseException:
            os.close(fd)
            raise
        return MachineLockHold(fd, self._holder_path, os.getpid())

    def holder(self) -> dict[str, object] | None:
        """Who the holder file names, plus `alive`; None when it names nobody readably."""
        try:
            raw = json.loads(self._holder_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(raw, dict):
            return None
        pid = raw.get("pid")
        if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
            return None
        return {**raw, "alive": self._alive(pid)}

    def _write_holder(self, holder: Mapping[str, object]) -> None:
        content = json.dumps({"pid": os.getpid(), "since": datetime.now(UTC).isoformat(), **holder})
        # mkstemp creates the file 0o600; the replace is atomic, so no reader sees half of it.
        fd, temporary = tempfile.mkstemp(dir=self._path.parent, prefix=".holder-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(content)
            os.replace(temporary, self._holder_path)
        finally:
            Path(temporary).unlink(missing_ok=True)

    @staticmethod
    def _alive(pid: int) -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True
