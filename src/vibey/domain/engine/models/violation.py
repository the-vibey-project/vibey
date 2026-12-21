# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.gate_rule import GateRule


@dataclass(frozen=True, slots=True)
class Violation:
    rule: GateRule
    item_id: str | None
    detail: str
