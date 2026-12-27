# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.dispatch_verdict import DispatchVerdict


@dataclass(frozen=True, slots=True)
class DispatchDecision:
    """What to do with the delivery. A `REDELAY` names when; a `DROP` never does."""

    verdict: DispatchVerdict
    not_before: datetime | None
    reason: str
