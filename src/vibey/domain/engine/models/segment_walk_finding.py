# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass

from vibey.domain.engine.models.segment_walk_finding_kind import SegmentWalkFindingKind


@dataclass(frozen=True, slots=True)
class SegmentWalkFinding:
    """One failed check, at the first seq of the segment or raw row it concerns."""

    kind: SegmentWalkFindingKind
    seq: int
    detail: str
