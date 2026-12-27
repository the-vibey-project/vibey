# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.failover_cause import FailoverCause


@dataclass(frozen=True, slots=True)
class FailoverPlan:
    target_engine: str
    effort: Effort
    cause: FailoverCause
    probe_not_before: datetime
