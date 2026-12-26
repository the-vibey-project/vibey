# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a discovery source measured about one candidate."""

import math
from dataclasses import dataclass

from vibey.domain.explorer.models.fit_assessment import FitAssessment


@dataclass(frozen=True, slots=True)
class CandidateFeatures:
    fit: FitAssessment
    bounded: bool
    verifiable: bool
    attention: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.attention) or self.attention < 0:
            raise ValueError("attention must be a finite, non-negative number")
