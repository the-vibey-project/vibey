# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ForgeRecordRow:
    """One sealed forge record as the ledger holds it.

    `record` is the canonical line the seal was computed over; the other fields are copies
    of what it says, kept so a reader can ask for records without parsing them all.
    `position` orders one `(forge, repository, forge_class)` chain, from 1.
    """

    forge: str
    repository: str
    forge_class: str
    position: int
    native_class: str
    native_id: str
    captured_at: datetime
    payload_sha256: str
    prev: str | None
    sha256: str
    record: str
