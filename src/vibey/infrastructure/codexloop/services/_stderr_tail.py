# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.codexloop.services.interfaces.stderr_tail_interface import (
    StderrTailInterface,
)


class _StderrTail(StderrTailInterface):
    """Rolling last-``STDERR_TAIL_BYTES`` of stderr."""

    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, chunk: bytes) -> None:
        from vibey.infrastructure.codexloop.services.process_support import ProcessSupport

        self._buf.extend(chunk)
        extra = len(self._buf) - ProcessSupport.STDERR_TAIL_BYTES
        if extra > 0:
            del self._buf[:extra]

    def text(self) -> str:
        return bytes(self._buf).decode("utf-8", errors="replace")
