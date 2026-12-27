# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reads a marketplace file with a byte cap, and never through a final symlink.

Callers resolve a path and check that it stays inside its marketplace before reading it; opening
with `O_NOFOLLOW` then refuses a symlink swapped in at the last component between that check and
this read. It also opens without blocking and refuses, from the open descriptor, anything that is
not a regular file (`NotRegularFileError`), so a FIFO, a folder or a device swapped in after an
`is_file()` check is never waited on or read. At most `limit + 1` bytes are ever read, so an
oversized file costs one cap of memory, not its size. Declared by
`interfaces/file_reader_interface.py::FileReaderInterface`.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

from vibey.capabilities.runners.models.file_too_large_error import FileTooLargeError
from vibey.capabilities.runners.models.not_regular_file_error import NotRegularFileError
from vibey.capabilities.runners.services.interfaces.bounded_file_reader_interface import (
    BoundedFileReaderInterface,
)


class BoundedFileReader(BoundedFileReaderInterface):
    """Declared by `interfaces/file_reader_interface.py::FileReaderInterface`."""

    def open_regular(self, path: Path) -> int:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            os.close(descriptor)
            raise NotRegularFileError(path)
        return descriptor

    def read_text(self, path: Path, limit: int) -> str:
        with os.fdopen(self.open_regular(path), "rb") as handle:
            data = handle.read(limit + 1)
        if len(data) > limit:
            raise FileTooLargeError(path, limit)
        return data.decode("utf-8")
