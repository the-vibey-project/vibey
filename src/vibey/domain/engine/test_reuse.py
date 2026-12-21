# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether a repeat test request is answered from a recorded run or runs again (sub-doctrine 8.e,
ADR-0045 section 7, issue #445).

8.e: "a repeat request receives the recorded result, while that result is still valid, instead of a
second execution; a request may always ask for a fresh run", and a dead-lettered run "is never
retried forever". ADR-0045 bounds the reuse: a cached failure is reused only inside a short window
and a pass inside a longer one; a key that has both passed and failed is contradictory evidence
(10.f), so it runs again; a key whose last run was dead-lettered stays parked until someone requeues
it (ADR-0024).

Pure: `now` is an argument, nothing here reads a clock or a file. Where the attempts come from is the
store's concern.

These classes' names begin with `Test` because they are the harness's vocabulary; pytest does not
collect them as long as a test module imports this module whole, as the tests here do.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import ClassVar, cast

from vibey.domain.engine.test_harness import TestOutcome


@dataclass(frozen=True, slots=True)
class RecordedAttempt:
    """One recorded attempt at running a key: still running (`outcome is None`) or finished."""

    run_id: str
    attempt: int
    outcome: TestOutcome | None
    recorded_at: datetime | None
    reusable: bool
    answered: bool = False

    def __post_init__(self) -> None:
        if self.attempt < 1:
            raise ValueError(f"attempt must be at least 1, got {self.attempt!r}")
        if self.outcome is not None and self.recorded_at is None:
            raise ValueError("recorded_at is required once an outcome is set")
        if self.recorded_at is not None and self.recorded_at.utcoffset() is None:
            raise ValueError("recorded_at must be timezone-aware")


class ReuseVerdict(StrEnum):
    EXECUTE = "execute"
    REUSE = "reuse"
    PARKED = "parked"


@dataclass(frozen=True, slots=True)
class ReuseDecision:
    """What to do with a request, why, and the evidence it rests on."""

    verdict: ReuseVerdict
    attempt: RecordedAttempt | None
    flaky: bool
    flaky_runs: tuple[str, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class TestReusePolicy:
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
