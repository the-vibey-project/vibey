# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.infrastructure.engine.models.fence_outcome import FenceOutcome


@dataclass(frozen=True, slots=True)
class FenceDecision:
    outcome: FenceOutcome
    holder_run_id: UUID | None = None
    broke_stale: bool = False
