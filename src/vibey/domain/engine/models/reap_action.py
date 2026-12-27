# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class ReapAction(StrEnum):
    """What the reaper does about it."""

    REQUEUE = "requeue"
    """Back to ready, the attempt already counted: every job is idempotent under replay."""

    DEAD_LETTER = "dead_letter"
    """Rejected without requeue, so the broker routes it to the queue's dead-letter queue,
    where condition (e) parks it."""

    PARK = "park"
    """A parked job and a ``human_gate`` row: a person decides, and no worker waits."""

    SURFACE = "surface"
    """Reported loudly -- the ledger, the log, ``vibey queue reap`` -- and nothing moved.
    Recorded once per sighting, fleet-wide: the ledger holds the sighting open until a pass
    that read the source whole no longer sees it."""

    CLEARED = "cleared"
    """A surfaced sighting that a later whole read no longer found: it closes the sighting,
    so its return is a new one (#1108 review finding 4)."""
