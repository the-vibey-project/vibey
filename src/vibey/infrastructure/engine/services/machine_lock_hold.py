# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""One acquisition of the machine's test lock (issue #450)."""

import fcntl
import json
import os
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.machine_lock_hold_interface import (
    MachineLockHoldInterface,
)


class MachineLockHold(MachineLockHoldInterface):
    """The locked descriptor, and the holder file that names this process."""

    def __init__(self, fd: int, holder_path: Path, pid: int) -> None:
        self._fd = fd
        self._holder_path = holder_path
        self._pid = pid
        self._released = False

    @property
    def fd(self) -> int:
        return self._fd

    def release(self) -> None:
        """Unlock and close. Calling it again does nothing.

        Call it only after every process that inherited the descriptor has exited: `LOCK_UN`
        releases the open file description they all share.
        """
        if self._released:
            return
        self._released = True
        self._remove_own_holder_file()
        fcntl.flock(self._fd, fcntl.LOCK_UN)
        os.close(self._fd)

    def _remove_own_holder_file(self) -> None:
        try:
            named = json.loads(self._holder_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(named, dict) and named.get("pid") == self._pid:
            self._holder_path.unlink(missing_ok=True)
