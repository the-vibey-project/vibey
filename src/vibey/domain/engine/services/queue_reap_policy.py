# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime

from vibey.domain.engine.models.dead_letter_peek import (
    DeadLetterPeek,
)
from vibey.domain.engine.models.held_work import HeldWork
from vibey.domain.engine.models.holder_state import HolderState
from vibey.domain.engine.models.queue_depth import QueueDepth
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_condition import ReapCondition
from vibey.domain.engine.models.reap_source import ReapSource
from vibey.domain.engine.models.reap_thresholds import (
    ReapThresholds,
)
from vibey.domain.engine.services.interfaces.dead_letter_interface import DeadLetterInterface
from vibey.domain.engine.services.interfaces.queue_reap_policy_interface import (
    QueueReapPolicyInterface,
)
from vibey.domain.engine.services.reap_verdict import ReapVerdict


class QueueReapPolicy(QueueReapPolicyInterface):
    """Judges held work, queues and dead letters against the declared thresholds.

    Pure: the measurement and ``now`` come in, a verdict or nothing goes out. The same
    judgement serves the PostgreSQL job queue and the broker, so both reap identically.
    """

    def judge_held(
        self,
        work: HeldWork,
        *,
        now: datetime,
        thresholds: ReapThresholds,
    ) -> ReapVerdict | None:
        """(a), (b) and (c) for one piece of held work; None while it is within bounds."""
        overdue = (now - work.deadline_at).total_seconds()
        if overdue <= thresholds.lease_grace_seconds:
            return None
        if work.attempts >= work.attempt_limit:
            return ReapVerdict(
                subject=work.subject,
                queue=work.queue,
                condition=ReapCondition.POISON,
                measured=float(work.attempts),
                threshold=float(work.attempt_limit),
                unit="attempts",
                action=ReapAction.DEAD_LETTER if work.can_dead_letter else ReapAction.PARK,
                detail={"overdue_seconds": overdue, "holder": work.holder.value},
                source=work.source,
            )
        condition = {
            HolderState.LIVE: ReapCondition.HUNG_HANDLER,
            HolderState.GONE: ReapCondition.HOLDER_GONE,
            HolderState.UNKNOWN: ReapCondition.LEASE_EXPIRED,
        }[work.holder]
        return ReapVerdict(
            subject=work.subject,
            queue=work.queue,
            condition=condition,
            measured=overdue,
            threshold=float(thresholds.lease_grace_seconds),
            unit="seconds past deadline",
            action=ReapAction.REQUEUE,
            detail={"attempts": work.attempts, "attempt_limit": work.attempt_limit},
            source=work.source,
        )

    def judge_queue(
        self, depth: QueueDepth, *, thresholds: ReapThresholds
    ) -> tuple[ReapVerdict, ...]:
        """(b), (d) and (e) for one queue measured once."""
        if depth.dead_letter:
            held = depth.ready + depth.unacked
            if held < thresholds.dead_letter_min_depth:
                return ()
            return (
                ReapVerdict(
                    subject=depth.queue,
                    queue=depth.queue,
                    condition=ReapCondition.DEAD_LETTERED,
                    measured=float(held),
                    threshold=float(thresholds.dead_letter_min_depth),
                    unit="messages",
                    action=ReapAction.PARK if depth.owned else ReapAction.SURFACE,
                    source=depth.source,
                ),
            )
        verdicts: list[ReapVerdict] = []
        if depth.unacked > 0 and depth.consumers == 0:
            verdicts.append(
                ReapVerdict(
                    subject=depth.queue,
                    queue=depth.queue,
                    condition=ReapCondition.HOLDER_GONE,
                    measured=float(depth.unacked),
                    threshold=0.0,
                    unit="unacknowledged messages with no consumer",
                    action=ReapAction.SURFACE,
                    source=depth.source,
                )
            )
        age = depth.oldest_ready_age_seconds
        if (
            depth.ready > 0
            and depth.consumers in (0, None)
            and age is not None
            and age >= thresholds.stale_ready_seconds
        ):
            verdicts.append(
                ReapVerdict(
                    subject=depth.queue,
                    queue=depth.queue,
                    condition=ReapCondition.STALE_READY,
                    measured=age,
                    threshold=float(thresholds.stale_ready_seconds),
                    unit=(
                        "seconds claimable and unclaimed"
                        if depth.source is ReapSource.JOB_QUEUE
                        else "seconds ready with no consumer"
                    ),
                    action=ReapAction.SURFACE,
                    detail={"ready": depth.ready},
                    source=depth.source,
                )
            )
        return tuple(verdicts)

    def judge_dead_letter(
        self,
        item: DeadLetterInterface,
        depth: QueueDepth,
        *,
        thresholds: ReapThresholds,
    ) -> ReapVerdict:
        """(e) for one dead letter read off ``depth``'s queue: parked if vibey owns the
        queue, surfaced if it does not. Never deleted either way."""
        return ReapVerdict(
            subject=item.identity,
            queue=item.queue,
            condition=ReapCondition.DEAD_LETTERED,
            measured=float(depth.ready + depth.unacked),
            threshold=float(thresholds.dead_letter_min_depth),
            unit="messages",
            action=ReapAction.PARK if depth.owned else ReapAction.SURFACE,
            detail={"origin_queue": item.origin_queue, "reason": item.reason},
            source=ReapSource.BROKER,
        )

    def judge_unread(self, peek: DeadLetterPeek) -> ReapVerdict | None:
        """(e) for the part of a dead-letter queue a bounded read did not reach.

        A read returns every message it takes to its place, and a reaper never removes
        one, so what lies past the read limit stays past it until a person clears the
        queue. That remainder is measured and surfaced on every pass -- never assumed
        parked, never dropped from the count (10.g). None when the read was whole.
        """
        if peek.complete:
            return None
        remaining = peek.depth - len(peek.items)
        return ReapVerdict(
            subject=peek.queue,
            queue=peek.queue,
            condition=ReapCondition.DEAD_LETTERED,
            measured=float(remaining),
            threshold=0.0,
            unit="dead letters past the read limit, not yet parked",
            action=ReapAction.SURFACE,
            detail={"read": len(peek.items), "depth": peek.depth},
            source=ReapSource.BROKER,
            episode=str(remaining),
        )
