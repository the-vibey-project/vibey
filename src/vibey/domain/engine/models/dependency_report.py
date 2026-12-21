# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.dependency_state import DependencyState


@dataclass(frozen=True, slots=True)
class DependencyReport:
    key: str
    state: DependencyState
    detail: str
    changed: bool = False
    fix: str = ""

    @property
    def ok(self) -> bool:
        return self.state == DependencyState.READY
