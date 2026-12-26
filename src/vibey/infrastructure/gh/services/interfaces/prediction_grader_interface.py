# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PredictionGrader` offers: interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
    from vibey.infrastructure.gh.models.prediction_track_record import PredictionTrackRecord
    from vibey.infrastructure.gh.models.run_outcome import RunOutcome


@runtime_checkable
class PredictionGraderInterface(Protocol):
    def grade(self, prediction: FeasibilityPrediction, outcome: RunOutcome | None) -> str: ...

    def tally(
        self, pairs: Iterable[tuple[FeasibilityPrediction, RunOutcome | None]]
    ) -> PredictionTrackRecord: ...

    def describe(self, record: PredictionTrackRecord) -> str: ...
