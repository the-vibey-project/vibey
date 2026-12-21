# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for the test reuse policy.

Mirrors `vibey/domain/test_reuse.py` (ADR-0016). Interfaces declare; they never consume. The domain
types are imported only under TYPE_CHECKING, never at run time.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.recorded_attempt import RecordedAttempt
    from vibey.domain.engine.models.reuse_decision import ReuseDecision


@runtime_checkable
class TestReusePolicyInterface(Protocol):
    """Decides whether a repeat test request reuses a recorded run, runs, or is parked."""

    def decide(
        self, attempts: Sequence[RecordedAttempt], *, now: datetime, fresh: bool, grant: bool
    ) -> ReuseDecision: ...
