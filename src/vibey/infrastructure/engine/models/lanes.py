# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class Lanes:
    """Every lane on this computer, found where the loops write them.

    A lane is one run of a `*loop` runner. Each writes `<cwd>/<state_dir>/runs/<run id>/
    events.jsonl` (the descriptors' run-events template), and this finds them the way the VS
    Code extension's `LaneTracker` does: in each root, and in every directory directly inside
    it. A lane's position is its file's size in bytes -- the offset a reader resumes after
    (sub-doctrine 10.g) -- never a timestamp.

    What it reports is what the files prove and nothing more (10.f): `finished` when the
    runner's last snapshot says the run ended, `running` when the file changed within
    `quiet_after` seconds, `quiet` when it has not; a lane whose file is older than
    `recent_within` is not listed. The transcript itself -- turns, tools, tokens -- is the
    live feed's to tail (`vibey serve`'s lane stream), not this list's.
    """

    QUIET_AFTER: Final = 120.0

    """Seconds without an event after which a running lane reads as quiet."""

    TAIL_MAX_BYTES: Final = 256 * 1024

    """The most bytes one tail read returns; the reader resumes from the offset it is given."""

    RECENT_WITHIN: Final = 24 * 60 * 60.0

    """A lane whose last event is older than this many seconds is not listed."""

    ENDED: Final[dict[str, str]] = {
        "completed": "completed",
        "failed": "failed",
        "winding_down": "stopped",
    }

    """A runner snapshot's status, read as how the lane ended."""
