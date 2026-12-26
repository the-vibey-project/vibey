# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The two operating-system calls the session lock makes."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ProcessOsInterface(Protocol):
    def link(self, source: str, destination: str) -> None:
        """Hard-link `source` at `destination`; raise `FileExistsError` when it is there."""
        ...

    def kill(self, pid: int, signal: int) -> None:
        """Send `signal` to `pid`; signal 0 only asks whether it can be signalled."""
        ...
