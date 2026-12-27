# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What is at a path, with the same answer on every Python (SP-LOOPS Task 6 review, must-fix 1).

`Path.is_file`, `is_dir` and `exists` changed in Python 3.14: they now answer False for every
`OSError`, where 3.12 raised every error but "not there". So a folder that cannot be searched read
as missing on 3.14 and raised on 3.12 -- a wrong "has no manifest", or a plugin skipped in silence.
This probe makes one `stat` (or `lstat`) call and treats only the errors 3.12's pathlib treated as
"not there" (`ABSENT`: ENOENT, ENOTDIR, EBADF, ELOOP) as an absent path; any other error is raised,
for the caller to name. `real` resolves a path the way `Path.resolve()` does on 3.13 and later
(`os.path.realpath`, never strict): 3.12's `resolve()` raised `RuntimeError` for a symlink loop
where 3.13+ return a path, so every caller resolves through `real` and then asks `kind`, which
reads the loop (ELOOP) as absent on every version. Declared by `interfaces/path_probe_interface.py::PathProbeInterface`.
"""

from __future__ import annotations

import errno
import os
import stat as stat_module
from collections.abc import Callable
from pathlib import Path
from typing import Final, Literal

from vibey.capabilities.runners.services.interfaces.path_probe_interface import PathProbeInterface


class PathProbe(PathProbeInterface):
    """Declared by `interfaces/path_probe_interface.py::PathProbeInterface`."""

    PathKind = Literal["file", "dir", "other"]

    FILE: Final[PathKind] = "file"

    DIR: Final[PathKind] = "dir"

    OTHER: Final[PathKind] = "other"

    ABSENT: Final = frozenset({errno.ENOENT, errno.ENOTDIR, errno.EBADF, errno.ELOOP})

    def __init__(
        self,
        stat: Callable[[Path], os.stat_result] = os.stat,
        lstat: Callable[[Path], os.stat_result] = os.lstat,
    ) -> None:
        self._stat = stat
        self._lstat = lstat

    def kind(self, path: Path, *, follow: bool = True) -> PathProbe.PathKind | None:
        try:
            mode = (self._stat if follow else self._lstat)(path).st_mode
        except OSError as exc:
            if exc.errno in PathProbe.ABSENT:
                return None
            raise
        if stat_module.S_ISREG(mode):
            return PathProbe.FILE
        if stat_module.S_ISDIR(mode):
            return PathProbe.DIR
        return PathProbe.OTHER

    def real(self, path: Path) -> Path:
        """Only for `..`-free input: on 3.12 a looping component followed by `..` is normalised
        lexically, not resolved (3.13 and later resolve it); every caller rejects `..` first."""
        return Path(os.path.realpath(path))

    def is_dir(self, path: Path) -> bool:
        return self.kind(path) == PathProbe.DIR

    def is_file(self, path: Path) -> bool:
        return self.kind(path) == PathProbe.FILE
