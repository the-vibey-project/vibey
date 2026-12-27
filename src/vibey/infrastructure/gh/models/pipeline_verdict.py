# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.stage_verdict import StageVerdict
from vibey.infrastructure.gh.services.gap import Gap


@dataclass(frozen=True)
class PipelineVerdict:
    """The whole path judged: the verdict, where it first fails, and why."""

    verdict: str
    stages: tuple[StageVerdict, ...]
    blocked_at: str | None
    shortfalls: tuple[Gap, ...]
    unknowns: tuple[Gap, ...]
    required: int
    required_measured: int

    @property
    def confidence(self) -> float:
        """The fraction of the coordinates this path requires that were measured. A path
        that requires nothing is judged on nothing unknown, so it is fully confident."""
        if not self.required:
            return 1.0
        return round(self.required_measured / self.required, 4)
