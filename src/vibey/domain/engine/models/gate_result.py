# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.gate_rule import GateRule
from vibey.domain.engine.models.violation import Violation


@dataclass(frozen=True, slots=True)
class GateResult:
    ok: bool
    mode: GateMode
    attempts: int
    violations: tuple[Violation, ...]
    rules_run: tuple[GateRule, ...]
