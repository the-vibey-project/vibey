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

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.test_outcome import TestOutcome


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
