# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.dead_letter_peek import DeadLetterPeek
    from vibey.domain.engine.models.held_work import HeldWork
    from vibey.domain.engine.models.queue_depth import QueueDepth
    from vibey.domain.engine.models.reap_thresholds import ReapThresholds
    from vibey.domain.engine.services.interfaces.dead_letter_interface import DeadLetterInterface


@runtime_checkable
class QueueReapPolicyInterface(Protocol):
    """Judges held work, queues and dead letters against the declared thresholds."""

    def judge_held(
        self, work: HeldWork, *, now: datetime, thresholds: ReapThresholds
    ) -> Any | None:
        """(a), (b) and (c); None while the work is within bounds."""
        ...

    def judge_queue(self, depth: QueueDepth, *, thresholds: ReapThresholds) -> tuple[Any, ...]:
        """(b), (d) and (e) for one queue."""
        ...

    def judge_dead_letter(
        self, item: DeadLetterInterface, depth: QueueDepth, *, thresholds: ReapThresholds
    ) -> Any:
        """(e) for one dead letter: parked if owned, surfaced if not."""
        ...

    def judge_unread(self, peek: DeadLetterPeek) -> Any | None:
        """(e) for the dead letters a bounded read did not reach; None when it was whole."""
        ...
