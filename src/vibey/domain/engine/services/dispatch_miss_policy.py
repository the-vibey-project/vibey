# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from datetime import datetime

from vibey.domain.engine.models.dispatch_decision import DispatchDecision
from vibey.domain.engine.models.dispatch_snapshot import DispatchSnapshot
from vibey.domain.engine.models.dispatch_verdict import DispatchVerdict
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.interfaces.dispatch_miss_policy_interface import (
    DispatchMissPolicyInterface,
)


class DispatchMissPolicy(DispatchMissPolicyInterface):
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
