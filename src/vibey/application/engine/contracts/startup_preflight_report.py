# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class StartupPreflightReport:
    """Everything the worker startup sweep learned before it claims work."""

    ineligible_engines: tuple[EngineId, ...]
    feasibility: FeasibilityAssessment
