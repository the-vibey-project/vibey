# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime
from pathlib import Path
from typing import Literal

from vibey.infrastructure.engine.services.interfaces.wire_log_reader_interface import (
    WireLogReaderInterface,
)


class WireLogReader(WireLogReaderInterface):
    """Reading the wire log back: the records, following them as they land, and the text
    `vibey llm tail` shows for each (see `wire_log.py` for what is written).

    The wire log also holds one `session` record per engine session (`session_log.py`), naming the
    file that session writes its events to. `follow_live` follows the wire log and the newest
    session's events together, and moves to the next session by itself when one starts, so the tail
    shows DESIGN, DECOMPOSE, BUILD and REVIEW in one stream."""

    POLL_SECONDS = 0.25

    WireRecord = dict[str, object]

    @staticmethod
    def parse_line(raw: bytes | str) -> WireLogReader.WireRecord | None:
        """One record, or None for a line that is not a JSON object (a torn or foreign line
        must not stop an operator watching)."""
        try:
            value = json.loads(raw)
        except ValueError:
            return None
        return value if isinstance(value, dict) else None

    @staticmethod
    def snapshot(path: Path) -> tuple[list[WireLogReader.WireRecord], int]:
        """Every whole record now in the file, and the offset just past the last whole line,
        which is where following continues so a half-written line is never read twice."""
        data = path.read_bytes()
        end = data.rfind(b"\n") + 1
        records = [
            r for r in map(WireLogReader.parse_line, data[:end].splitlines()) if r is not None
        ]
        return records, end

    @staticmethod
    def start_of_latest_call(records: list[WireLogReader.WireRecord]) -> int:
        """Index of the first record of the most recent call: its first attempt's request."""
        for index in range(len(records) - 1, -1, -1):
            if records[index].get("kind") == "request" and records[index].get("attempt") == 1:
                return index
        return 0

    @staticmethod
    def follow_records(
        path: Path,
        offset: int,
        *,
        poll_seconds: float = POLL_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> Iterator[WireLogReader.WireRecord]:
        """Records as they are appended, from `offset`, forever. The file may not exist yet,
        and may shrink (the operator removed it, or it was rotated): following then starts over
        from its beginning."""
        from vibey.infrastructure.engine.services.line_tailer import LineTailer

        tailer = LineTailer(path, offset)
        while True:
            records = tailer.read_new()
            if not records:
                sleep(poll_seconds)
                continue
            yield from records

    Source = Literal["wire", "run"]

    @staticmethod
    def follow_live(
        path: Path,
        offset: int,
        *,
        session: WireLogReader.WireRecord | None = None,
        session_offset: int = 0,
        poll_seconds: float = POLL_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> Iterator[
        tuple[WireLogReader.Source, WireLogReader.WireRecord, WireLogReader.WireRecord | None]
    ]:
        """The wire log and the newest engine session's events, together, forever.

        Yields `("wire", record, None)` for each wire-log record and `("run", event, session)` for
        each event of the session it belongs to. A `session` record in the wire log switches the
        follow to that session's file at once; the one being left is read to its end first, so none
        of its last events are lost. `session` and `session_offset` say where to pick up a session
        the caller has already shown."""
        from vibey.infrastructure.engine.services.line_tailer import LineTailer

        wire = LineTailer(path, offset)
        current = session
        run = LineTailer(Path(str(session["events_path"])), session_offset) if session else None
        while True:
            moved = False
            for record in wire.read_new():
                moved = True
                if record.get("kind") == "session":
                    if run is not None:
                        for event in run.read_new():
                            yield "run", event, current
                    current = record
                    run = LineTailer(Path(str(record["events_path"])))
                yield "wire", record, None
            if run is not None:
                for event in run.read_new():
                    moved = True
                    yield "run", event, current
            if not moved:
                sleep(poll_seconds)

    @staticmethod
    def session_events(
        session: WireLogReader.WireRecord,
    ) -> tuple[list[WireLogReader.WireRecord], int]:
        """What a session's event file holds now, and the offset to follow from; nothing yet when
        the runner has not created it."""
        path = Path(str(session["events_path"]))
        return WireLogReader.snapshot(path) if path.exists() else ([], 0)

    @staticmethod
    def last_session_index(records: list[WireLogReader.WireRecord]) -> int | None:
        """Index of the newest `session` record, if any."""
        for index in range(len(records) - 1, -1, -1):
            if records[index].get("kind") == "session":
                return index
        return None

    @staticmethod
    def _clock(record: Mapping[str, object]) -> str:
        stamp = record.get("ts")
        try:
            return datetime.fromisoformat(str(stamp)).astimezone().strftime("%H:%M:%S")
        except ValueError:
            return "--:--:--"

    @staticmethod
    def _number(value: object) -> float | None:
        return (
            float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None
        )

    _RESULT_LIMIT = 300

    _ARGUMENT_LIMIT = 240

    @staticmethod
    def _brief(value: object, limit: int) -> str:
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        text = " ".join(text.split())
        return text if len(text) <= limit else text[: limit - 1].rstrip() + "\u2026"

    @staticmethod
    def _seconds(milliseconds: object) -> str:
        number = WireLogReader._number(milliseconds)
        return "?" if number is None else f"{number / 1000:.1f}s"
