# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Mirrors `vibey/infrastructure/driver/probe_directory.py` (ADR-0016). Declares only."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ProbeDirectoryInterface(Protocol):
    def prepare(self) -> str:
        """The private, empty directory the probe runs in, made ready now. A planted file,
        a symlink or loose permissions are removed rather than trusted; a directory that
        belongs to another user is refused (PermissionError)."""
        ...
