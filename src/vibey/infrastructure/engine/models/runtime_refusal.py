# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.engine.models.runtime_problem import RuntimeProblem


@dataclass(frozen=True, slots=True)
class RuntimeRefusal:
    """A runtime `vet` refuses, and why. A value type; its text is the runtime then the reason."""

    runtime: str
    reason: RuntimeProblem

    def __str__(self) -> str:
        return f"{self.runtime} {self.reason.value}"
