# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The private directory the worker's failover probe runs in (ADR-0070, SD-01 s.4).

`claude -p` loads `.claude/settings.json`, hooks and `CLAUDE.md` from its working directory,
so that directory decides what the probe may execute. A shared temporary directory is
world-writable and a repository is untrusted, so the probe gets a directory only this user
can write: created 0700 under vibey's state folder, owned by this user, not a symlink and
empty -- checked, and made so, before EVERY probe, because anything could have been planted
since the last one.
"""

import os
import shutil
import stat
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.probe_directory_interface import (
    ProbeDirectoryInterface,
)


class ProbeDirectory(ProbeDirectoryInterface):
    """Declared by `interfaces/probe_directory_interface.py`."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def prepare(self) -> str:
        root = self._root
        root.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            status = root.lstat()
        except FileNotFoundError:
            return self._create()
        if status.st_uid != os.getuid():
            raise PermissionError(
                f"{root} is not owned by this user; refusing to run a probe in it"
            )
        if stat.S_ISLNK(status.st_mode) or not stat.S_ISDIR(status.st_mode):
            root.unlink()  # a link is removed, never followed
            return self._create()
        if stat.S_IMODE(status.st_mode) != 0o700 or any(root.iterdir()):
            shutil.rmtree(root)  # does not follow links inside it either
            return self._create()
        return str(root)

    def _create(self) -> str:
        self._root.mkdir(mode=0o700)
        self._root.chmod(0o700)  # the umask may have narrowed the mode, never widened it
        return str(self._root)
