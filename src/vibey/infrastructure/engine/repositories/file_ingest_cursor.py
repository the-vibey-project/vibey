# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where ingest got to in one measurement log (8.g, #650): a position and the digest found
there, kept beside the log, so a rewritten log is noticed and never half-read."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Final

from vibey.infrastructure.engine.repositories.interfaces.file_ingest_cursor_interface import (
    FileIngestCursorInterface,
)


class FileIngestCursor(FileIngestCursorInterface):
    SUFFIX: Final = ".ingested"

    def load(self, log: Path) -> tuple[int, str] | None:
        cursor = log.with_name(log.name + self.SUFFIX)
        try:
            text = cursor.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            seq, digest = data.get("seq"), data.get("digest")
            if (
                isinstance(seq, int)
                and not isinstance(seq, bool)
                and seq >= 1
                and isinstance(digest, str)
            ):
                return seq, digest
        raise ValueError(f"ingest cursor {cursor} is not a cursor")

    def save(self, log: Path, seq: int, digest: str) -> None:
        """Replaced whole: a crash leaves the old cursor or the new one, never a torn one."""
        cursor = log.with_name(log.name + self.SUFFIX)
        handle, temporary = tempfile.mkstemp(dir=cursor.parent, prefix=cursor.name)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump({"seq": seq, "digest": digest}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, cursor)
        finally:
            Path(temporary).unlink(missing_ok=True)
