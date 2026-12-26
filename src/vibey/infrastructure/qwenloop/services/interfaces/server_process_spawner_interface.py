# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Starting a managed model server; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import IO, Protocol, runtime_checkable


@runtime_checkable
class ServerProcessSpawnerInterface(Protocol):
    async def spawn(self, argv: Sequence[str], *, log: IO[bytes]) -> int:
        """Start `argv` in its own process group, both streams to `log`; return its pid."""
        ...
