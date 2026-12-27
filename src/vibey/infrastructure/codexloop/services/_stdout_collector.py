# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.codexloop.services.interfaces.stdout_collector_interface import (
    StdoutCollectorInterface,
)


class _StdoutCollector(StdoutCollectorInterface):
    """Bound stdout to ``max_line_bytes`` per line; skip overflow until newline."""

    def __init__(self, max_line_bytes: int) -> None:
        self.max_line_bytes = max_line_bytes
        self.lines: list[str] = []
        self.truncated_lines = 0
        self._buf = bytearray()
        self._skipping = False

    def feed(self, chunk: bytes) -> None:
        offset = 0
        length = len(chunk)
        while offset < length:
            if self._skipping:
                nl = chunk.find(b"\n", offset)
                if nl == -1:
                    return
                self._skipping = False
                offset = nl + 1
                continue
            nl = chunk.find(b"\n", offset)
            end = length if nl == -1 else nl
            piece = chunk[offset:end]
            space = self.max_line_bytes - len(self._buf)
            if len(piece) > space:
                if space > 0:
                    self._buf.extend(piece[:space])
                self._emit(truncated=True)
                if nl == -1:
                    self._skipping = True
                    return
                offset = nl + 1
                continue
            self._buf.extend(piece)
            if nl == -1:
                return
            self._emit(truncated=False)
            offset = nl + 1

    def flush(self) -> None:
        if self._buf:
            self._emit(truncated=False)

    def _emit(self, *, truncated: bool) -> None:
        if truncated:
            self.truncated_lines += 1
        self.lines.append(bytes(self._buf).decode("utf-8", errors="replace"))
        self._buf.clear()
