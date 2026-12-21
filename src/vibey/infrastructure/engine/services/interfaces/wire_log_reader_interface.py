# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WireLogReader` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class WireLogReaderInterface(Protocol):
    @staticmethod
    def parse_line(raw: bytes | str) -> Any | None:
        """One record, or None for a line that is not a JSON object (a torn or foreign line must not stop an operator watching)."""
        ...

    @staticmethod
    def snapshot(path: Path) -> tuple[list[Any], int]:
        """Every whole record now in the file, and the offset just past the last whole line, which is where following continues so a half-written line is never read twice."""
        ...

    @staticmethod
    def start_of_latest_call(records: list[Any]) -> int:
        """Index of the first record of the most recent call: its first attempt's request."""
        ...

    @staticmethod
    def follow_records(
        path: Path, offset: int, *, poll_seconds: float = ..., sleep: Callable[[float], None] = ...
    ) -> Iterator[Any]:
        """Records as they are appended, from `offset`, forever. The file may not exist yet, and may shrink (the operator removed it, or it was rotated): following then starts over from its beginning."""
        ...

    @staticmethod
    def follow_live(
        path: Path,
        offset: int,
        *,
        session: Any | None = ...,
        session_offset: int = ...,
        poll_seconds: float = ...,
        sleep: Callable[[float], None] = ...,
    ) -> Iterator[tuple[Any, Any, Any | None]]:
        """The wire log and the newest engine session's events, together, forever."""
        ...

    @staticmethod
    def session_events(session: Any) -> tuple[list[Any], int]:
        """What a session's event file holds now, and the offset to follow from; nothing yet when the runner has not created it."""
        ...

    @staticmethod
    def last_session_index(records: list[Any]) -> int | None:
        """Index of the newest `session` record, if any."""
        ...
