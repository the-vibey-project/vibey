# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import ClassVar, cast

from vibey.domain.engine.models.recorded_attempt import RecordedAttempt
from vibey.domain.engine.models.reuse_decision import ReuseDecision
from vibey.domain.engine.models.reuse_verdict import ReuseVerdict
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.services.interfaces.test_reuse_policy_interface import (
    TestReusePolicyInterface,
)


@dataclass(frozen=True, slots=True)
class TestReusePolicy(TestReusePolicyInterface):
    """Decides, from a key's recorded attempts, whether to reuse, run or park."""

    __test__: ClassVar[bool] = False

    pass_ttl: timedelta
    fail_ttl: timedelta

    def __post_init__(self) -> None:
        if self.pass_ttl < timedelta(0) or self.fail_ttl < timedelta(0):
            raise ValueError("a ttl must not be negative")

    def decide(
        self,
        attempts: Sequence[RecordedAttempt],
        *,
        now: datetime,
        fresh: bool,
        grant: bool,
    ) -> ReuseDecision:
        if now.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        # Ordered by attempt number, never by position; a running attempt has no say.
        terminal = [a for a in sorted(attempts, key=lambda a: a.attempt) if a.outcome is not None]
        latest = terminal[-1] if terminal else None
        latest_outcome = latest.outcome if latest else None

        if (
            latest is not None
            and latest_outcome is not None
            and latest_outcome.is_dead_letter()
            and not latest.answered
            and not grant
        ):
            return self._decision(
                ReuseVerdict.PARKED,
                f"run {latest.run_id} ended {latest_outcome.value}; "
                f"requeue it with `vibey test requeue {latest.run_id}`",
                attempt=latest,
            )
        if grant:
            return self._decision(ReuseVerdict.EXECUTE, "a requeue granted a new run")
        if fresh:
            return self._decision(ReuseVerdict.EXECUTE, "a fresh run was requested")

        evidence = [
            a for a in terminal if a.reusable and cast(TestOutcome, a.outcome).is_reusable()
        ]
        passed = [a for a in evidence if a.outcome is TestOutcome.PASSED]
        failed = [a for a in evidence if a.outcome is TestOutcome.FAILED]
        if passed and failed:
            p, f = passed[-1].run_id, failed[-1].run_id
            return ReuseDecision(
                ReuseVerdict.EXECUTE,
                None,
                True,
                (p, f),
                f"this input has both passed (run {p}) and failed (run {f}); "
                "the evidence is contradictory, so it runs again",
            )
        if latest is None or latest_outcome is None:
            return self._decision(ReuseVerdict.EXECUTE, "no recorded result for this input")
        if not latest.reusable or not latest_outcome.is_reusable():
            return self._decision(
                ReuseVerdict.EXECUTE, "the latest recorded run of this input is not reusable"
            )
        recorded_at = cast(datetime, latest.recorded_at)
        ttl = self.pass_ttl if latest_outcome is TestOutcome.PASSED else self.fail_ttl
        if now - recorded_at <= ttl:
            return self._decision(
                ReuseVerdict.REUSE,
                f"reusing run {latest.run_id}, recorded {recorded_at.isoformat()}",
                attempt=latest,
            )
        return self._decision(
            ReuseVerdict.EXECUTE,
            f"the recorded result from {recorded_at.isoformat()} has expired",
        )

    @staticmethod
    def _decision(
        verdict: ReuseVerdict, reason: str, *, attempt: RecordedAttempt | None = None
    ) -> ReuseDecision:
        """A decision that is not about flakiness: no flaky marker, no flaky runs."""
        return ReuseDecision(verdict, attempt, False, (), reason)
