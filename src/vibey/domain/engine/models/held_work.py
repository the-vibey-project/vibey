# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.holder_state import HolderState
from vibey.domain.engine.models.reap_source import ReapSource


@dataclass(frozen=True, slots=True)
class HeldWork:
    """One piece of work somebody holds: a leased job, or an unacknowledged delivery."""

    subject: str
    """What is held: a job id, or a delivery's identity."""

    queue: str
    deadline_at: datetime
    """When the holder's claim runs out unless its heartbeat pushes it on: a lease's
    ``lease_expires_at``, or a delivery's last heartbeat plus its processing deadline."""

    attempts: int
    """How many times it has been handed out, this time included."""

    attempt_limit: int
    """How many hand-outs it may have: a job's ``max_attempts``, a queue's delivery limit."""

    holder: HolderState = HolderState.UNKNOWN
    can_dead_letter: bool = False
    """Whether the queue it came from has a dead-letter queue to reject it into."""

    source: ReapSource = ReapSource.JOB_QUEUE
