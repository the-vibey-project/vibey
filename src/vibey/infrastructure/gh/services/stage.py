# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.stage_interface import StageInterface

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.requirement import Requirement


@dataclass(frozen=True)
class Stage(StageInterface):
    """One step of the pipeline and the requirement vector `r` it places on the state."""

    name: str
    requirements: tuple[Requirement, ...] = ()
    summary: str = ""

    @classmethod
    def needing(cls, name: str, summary: str, *materials: str) -> Stage:
        """A stage that needs each named material fully available, and nothing else."""
        from vibey.infrastructure.gh.services.requirement import Requirement

        return cls(name, tuple(Requirement(m, "availability") for m in materials), summary)
