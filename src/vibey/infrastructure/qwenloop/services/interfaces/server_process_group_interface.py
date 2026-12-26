# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Asking after, and signalling, a server's process group."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ServerProcessGroupInterface(Protocol):
    def alive(self, pid: int) -> bool:
        """Whether the process still exists, whoever owns it."""
        ...

    def signal(self, pid: int, signum: int) -> None:
        """Signal the group; raise `ProcessLookupError` when it is already gone."""
        ...
