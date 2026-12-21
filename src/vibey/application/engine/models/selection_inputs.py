# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.job_requirement import JobRequirement


@dataclass(frozen=True, slots=True)
class SelectionInputs:
    requirement: JobRequirement
    affinity: EngineId | None
    independence_waived: bool = False
    """True when a ``build.verify`` job's implementer-exclusion was dropped
    because honoring it would have left the configured pool with nobody to
    review at all. The reviewing engine is then the implementer, and
    ``BuildVerifyHandler`` must say so on the ledger -- a non-independent
    diff review is allowed here, never hidden."""
