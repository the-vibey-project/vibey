# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.recorded_attempt import RecordedAttempt
from vibey.domain.engine.models.reuse_verdict import ReuseVerdict


@dataclass(frozen=True, slots=True)
class ReuseDecision:
    """What to do with a request, why, and the evidence it rests on."""

    verdict: ReuseVerdict
    attempt: RecordedAttempt | None
    flaky: bool
    flaky_runs: tuple[str, ...]
    reason: str
