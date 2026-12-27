# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Which ledger events are records about the queue (7.c)."""

from __future__ import annotations

from typing import ClassVar

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.interfaces.queue_record_policy_interface import (
    QueueRecordPolicyInterface,
)


class QueueRecordPolicy(QueueRecordPolicyInterface):
    """The queue's own records: the job lifecycle, priority moves and reaps."""

    KINDS: ClassVar[frozenset[str]] = frozenset(
        {
            EventKind.JOB_ENQUEUED,
            EventKind.JOB_CLAIMED,
            EventKind.JOB_LEASE_RENEWED,
            EventKind.JOB_SUCCEEDED,
            EventKind.JOB_ATTEMPT_FAILED,
            EventKind.JOB_DEFERRED,
            EventKind.JOB_PARKED,
            EventKind.JOB_ATTEMPTS_GRANTED,
            EventKind.JOB_LEASE_EXPIRED,
            EventKind.JOB_RELEASED,
            EventKind.JOB_DISPATCHED,
            EventKind.JOB_PRIORITY_BUMPED,
            EventKind.JOB_PRIORITY_UNBUMPED,
            EventKind.JOB_PRIORITY_REFUSED,
            EventKind.QUEUE_REAPED,
        }
    )

    def describes_a_job(self, kind: object) -> bool:
        return isinstance(kind, str) and kind in QueueRecordPolicy.KINDS
