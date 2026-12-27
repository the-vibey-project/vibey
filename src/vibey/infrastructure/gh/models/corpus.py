# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.infrastructure.gh.models.canary_case import CanaryCase
from vibey.infrastructure.gh.models.defect_class import DefectClass


@dataclass(frozen=True)
class Corpus:
    """Every case, every class, the commit the cases are edits against, and the digest of
    the file they were read from -- so a measurement names exactly what it measured."""

    schema: str
    pin: str
    classes: Mapping[str, DefectClass]
    cases: tuple[CanaryCase, ...]
    digest: str

    @property
    def defects(self) -> tuple[CanaryCase, ...]:
        return tuple(case for case in self.cases if case.is_defect)

    @property
    def controls(self) -> tuple[CanaryCase, ...]:
        return tuple(case for case in self.cases if not case.is_defect)
