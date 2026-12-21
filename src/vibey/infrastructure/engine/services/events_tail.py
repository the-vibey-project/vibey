# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Follows an append-only events.jsonl by byte offset, so a half-written line is not lost.

Re-reading the whole file and counting lines read a line the engine was still writing,
failed to parse it once, and never came back to it. This reads only the bytes appended
since the last call and returns a line only once its newline has arrived.
"""

from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from vibey.infrastructure.engine.services.interfaces.events_tail_interface import (
    EventsTailInterface,
)


class EventsTail(EventsTailInterface):
    """Complete lines of a growing file, each returned exactly once.

    `opener` is how the file is opened, for a caller that must not follow a link the writer
    could have planted (`ContainedFiles.open_read`); it returns None while the file is absent."""

    def __init__(self, path: Path, opener: Callable[[], BinaryIO | None] | None = None) -> None:
        self._path = path
        self._opener = opener
        self._offset = 0
        self._pending = b""

    def read_new(self) -> list[str]:
        try:
            handle = self._opener() if self._opener is not None else self._path.open("rb")
        except FileNotFoundError:
            return []
        if handle is None:
            return []
        with handle:
            handle.seek(self._offset)
            chunk = handle.read()
        self._offset += len(chunk)
        *complete, self._pending = (self._pending + chunk).split(b"\n")
        return [line.decode("utf-8", errors="replace") for line in complete]

    def flush(self) -> list[str]:
        remainder, self._pending = self._pending, b""
        return [remainder.decode("utf-8", errors="replace")] if remainder else []
