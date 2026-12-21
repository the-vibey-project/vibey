# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.setup_step import SetupStep


@dataclass(frozen=True, slots=True)
class SetupReport:
    steps: tuple[SetupStep, ...]

    @property
    def ok(self) -> bool:
        return not any(step.status == "failed" for step in self.steps)
