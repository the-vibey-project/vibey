# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a dispatch that could not be claimed means (ADR-0044 section 5, sub-doctrine 8.b).

In the RabbitMQ backend a worker takes a delivery, then claims its row with a fenced
compare-and-set. When that claim misses, the worker must choose: drop the message (it is stale,
terminal, parked, or blocked behind a dependency whose release will dispatch it again) or re-delay
it (a live lease holds it, or it is not due yet). Wrong either way loses a job or spins it forever,
so the choice is a pure function of a snapshot of the row. `now` is an argument, never a clock.

Reading the snapshot is the database's job, and acting on the decision is the worker's.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final

from vibey.domain.engine.interfaces.dispatch_policy_interface import DispatchMissPolicyInterface
from vibey.domain.engine.job import JobState


@dataclass(frozen=True, slots=True)
class DispatchSnapshot:
    """The row a missed claim looked at. `state` is the stored text, which a newer vibey may widen."""

    state: str
    dispatch_seq: int
    run_after: datetime
    lease_expires_at: datetime | None
    deps_met: bool


class DispatchVerdict(StrEnum):
    DROP = "drop"
    REDELAY = "redelay"


@dataclass(frozen=True, slots=True)
class DispatchDecision:
    """What to do with the delivery. A `REDELAY` names when; a `DROP` never does."""

    verdict: DispatchVerdict
    not_before: datetime | None
    reason: str


class DispatchMissPolicy:
    """Decides, from the row a missed claim found, whether to drop the delivery or redelay it."""

    def decide(
        self, snapshot: DispatchSnapshot | None, message_seq: int, now: datetime
    ) -> DispatchDecision:
        """The first rule that matches wins; the order is the contract."""
        if snapshot is None:
            return self._drop("unknown job")
        if snapshot.dispatch_seq != message_seq:
            return self._drop("stale generation")
        if snapshot.state not in (JobState.READY.value, JobState.LEASED.value):
            return self._drop(f"not claimable: {snapshot.state}")
        lease = snapshot.lease_expires_at
        if snapshot.state == JobState.LEASED.value and lease is not None and lease >= now:
            return self._redelay(max(lease, snapshot.run_after), "held by a live lease")
        if snapshot.state == JobState.READY.value and not snapshot.deps_met:
            return self._drop("blocked; its release will dispatch it")
        if snapshot.run_after > now:
            return self._redelay(snapshot.run_after, "not due")
        return self._redelay(now, "claim raced; retry now")

    @staticmethod
    def _drop(reason: str) -> DispatchDecision:
        return DispatchDecision(DispatchVerdict.DROP, None, reason)

    @staticmethod
    def _redelay(not_before: datetime, reason: str) -> DispatchDecision:
        return DispatchDecision(DispatchVerdict.REDELAY, not_before, reason)


DISPATCH_MISS_POLICY: Final[DispatchMissPolicyInterface] = DispatchMissPolicy()
"""Stateless, so one instance serves every worker."""
