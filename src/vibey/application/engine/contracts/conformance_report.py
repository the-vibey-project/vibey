# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.contracts.conformance_check_result import ConformanceCheckResult
from vibey.domain.engine.models.engine_id import EngineId


@dataclass(frozen=True, slots=True)
class ConformanceReport:
    engine_id: EngineId
    checks: tuple[ConformanceCheckResult, ...]

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks)
