# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `LaneScanner` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LaneScannerInterface(Protocol):
    def lanes(self) -> list[dict[str, object]]:
        """Every recent lane, newest first."""
        ...

    def tail(self, events_path: str, after: int, *, max_bytes: int = ...) -> dict[str, object]:
        """The complete lines of a listed lane's events file after byte `after`, and the offset to resume from. A partial last line is left for the next read; an offset past the end (the file was replaced) restarts from 0. Raises `UnknownLane` for a path that is not a lane `_discover` finds: nothing else is ever opened."""
        ...
