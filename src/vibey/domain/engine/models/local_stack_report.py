# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.dependency_report import DependencyReport


@dataclass(frozen=True, slots=True)
class LocalStackReport:
    host_label: str
    reports: tuple[DependencyReport, ...]

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.reports)

    @property
    def changed(self) -> bool:
        return any(r.changed for r in self.reports)
