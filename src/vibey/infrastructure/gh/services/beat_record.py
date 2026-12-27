# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.beat_record_interface import BeatRecordInterface


@dataclass(frozen=True)
class BeatRecord(BeatRecordInterface):
    """What one `sovereign --beat` did: when, whether it published, and why. Satisfies
    `BeatRecordInterface` by shape: a frozen dataclass cannot inherit the protocol's
    read-only properties."""

    at: float
    published: bool
    reason: str
    # Set while the Sabbath holds (8.i): the epoch second the window closes. A beat that
    # rests is alive, and `status` must say so rather than read the silence as death.
    resting_until: float | None = None

    def write(self, path: Path) -> None:
        """Atomically: a status read never sees half a record."""
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(f".{path.name}.partial")
        body: dict[str, object] = {
            "at": self.at,
            "published": self.published,
            "reason": self.reason,
        }
        if self.resting_until is not None:
            body["resting_until"] = self.resting_until
        partial.write_text(json.dumps(body) + "\n", encoding="utf-8")
        os.replace(partial, path)

    @classmethod
    def read(cls, path: Path) -> BeatRecord | None:
        try:
            body = json.loads(path.read_text(encoding="utf-8"))
            resting = body.get("resting_until")
            return cls(
                float(body["at"]),
                bool(body["published"]),
                str(body["reason"]),
                None if resting is None else float(resting),
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
