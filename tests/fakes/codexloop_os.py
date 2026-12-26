# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An in-memory process table and hard links, for the codexloop session lock."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from vibey.infrastructure.codexloop.services.interfaces.process_os_interface import (
    ProcessOsInterface,
)


class FakeProcessOs(ProcessOsInterface):
    """`alive` is the PID table. `link` copies into the destination and refuses one that
    exists, as a hard link does. `link_error` and `kill_error` script a failing call."""

    def __init__(
        self,
        alive: Iterable[int] = (),
        *,
        link_error: OSError | None = None,
        kill_error: OSError | None = None,
    ) -> None:
        self.alive = set(alive)
        self.links: dict[str, str] = {}
        self._link_error = link_error
        self._kill_error = kill_error

    def link(self, source: str, destination: str) -> None:
        if self._link_error is not None:
            raise self._link_error
        target = Path(destination)
        if target.exists():
            raise FileExistsError(destination)
        target.write_text(Path(source).read_text(encoding="utf-8"), encoding="utf-8")
        self.links[destination] = source

    def kill(self, pid: int, signal: int) -> None:
        if self._kill_error is not None:
            raise self._kill_error
        if pid not in self.alive:
            raise ProcessLookupError(pid)
