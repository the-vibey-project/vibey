# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass

from vibey.domain.engine.models.segment_walk_finding import SegmentWalkFinding


@dataclass(frozen=True, slots=True)
class SegmentWalk:
    """The result of walking a project's segments: how far they reach and what failed."""

    last_seq: int
    findings: tuple[SegmentWalkFinding, ...]

    @property
    def ok(self) -> bool:
        return not self.findings
