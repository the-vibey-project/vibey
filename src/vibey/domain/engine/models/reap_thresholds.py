# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.queue_reap import QueueReap


@dataclass(frozen=True, slots=True)
class ReapThresholds:
    """The declared thresholds (12.c). The defaults are the ``[queue.reap]`` defaults."""

    lease_grace_seconds: int = QueueReap.DEFAULT_LEASE_GRACE_SECONDS
    """How far past its deadline held work may run before it is reaped. The deadline is
    already the heartbeat's own bound, so the default adds nothing to it."""

    stale_ready_seconds: int = QueueReap.DEFAULT_STALE_READY_SECONDS
    """How long ready work may wait with nobody to take it before it is surfaced."""

    dead_letter_min_depth: int = QueueReap.DEFAULT_DEAD_LETTER_MIN_DEPTH
    """How many dead letters a dead-letter queue must hold before it is acted on. One:
    a single dead letter is already work nobody is doing."""

    def __post_init__(self) -> None:
        if self.lease_grace_seconds < 0:
            raise ValueError("lease_grace_seconds must not be negative")
        if self.stale_ready_seconds < 1:
            raise ValueError("stale_ready_seconds must be at least 1")
        if self.dead_letter_min_depth < 1:
            raise ValueError("dead_letter_min_depth must be at least 1")
