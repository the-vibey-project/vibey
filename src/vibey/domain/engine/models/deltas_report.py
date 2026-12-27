# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.assumption_delta import AssumptionDelta
from vibey.domain.engine.models.finding_delta import FindingDelta


@dataclass(frozen=True, slots=True)
class DeltasReport:
    assumptions: tuple[AssumptionDelta, ...]
    findings: tuple[FindingDelta, ...]
