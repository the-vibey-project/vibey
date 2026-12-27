# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.line_tailer_interface import (
    LineTailerInterface,
)
from vibey.infrastructure.engine.services.wire_log_reader import WireLogReader


class LineTailer(LineTailerInterface):
    """The whole lines appended to one file since an offset. A file that does not exist yet
    has none, and one that shrinks (removed, rotated) is read again from its beginning. A
    half-written last line is held until its newline arrives, so it is never read twice."""

    __slots__ = ("offset", "path", "_pending")

    def __init__(self, path: Path, offset: int = 0) -> None:
        self.path = path
        self.offset = offset
        self._pending = b""

    def read_new(self) -> list[WireLogReader.WireRecord]:
        try:
            size = self.path.stat().st_size
        except FileNotFoundError:
            return []
        if size < self.offset:
            self.offset, self._pending = 0, b""
        if size == self.offset:
            return []
        with self.path.open("rb") as handle:
            handle.seek(self.offset)
            data = handle.read()
        self.offset += len(data)
        *lines, self._pending = (self._pending + data).split(b"\n")
        return [record for record in map(WireLogReader.parse_line, lines) if record is not None]
