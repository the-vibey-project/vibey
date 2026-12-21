# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.announce_records import AnnounceRecords


@dataclass(frozen=True)
class Announcement:
    """The message, how much of it there is, and what it means for the watermark.

    `position` is KNOWN, UNKNOWN or REANCHORED (see `Position`). `duplicate` is set when this
    exact commit was already announced for this branch: identity, not time, makes a re-run
    or a replay a repeat, and a repeat is not posted again.
    """

    content: str
    listed: int = 0
    surfaces: int = 0
    position: str = AnnounceRecords.KNOWN
    duplicate: bool = False
