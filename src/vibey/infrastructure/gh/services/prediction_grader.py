# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterable

from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
from vibey.infrastructure.gh.models.prediction_track_record import PredictionTrackRecord
from vibey.infrastructure.gh.models.run_outcome import RunOutcome
from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.interfaces.prediction_grader_interface import (
    PredictionGraderInterface,
)


class PredictionGrader(PredictionGraderInterface):
    """Grades a categorical prediction. `GradedEstimator` cannot: its grade is a numeric
    error, and "blocked at this stage" has no difference to take."""

    def grade(self, prediction: FeasibilityPrediction, outcome: RunOutcome | None) -> str:
        """`hit`, `miss`, `ungraded` (an unknown verdict claims nothing) or `pending`."""
        if prediction.verdict == Feasibility.UNKNOWN:
            return "ungraded"
        if outcome is None:
            return "pending"
        expected = prediction.blocked_at if prediction.verdict == Feasibility.NO else None
        return "hit" if outcome.failed_at == expected else "miss"

    def tally(
        self, pairs: Iterable[tuple[FeasibilityPrediction, RunOutcome | None]]
    ) -> PredictionTrackRecord:
        grades = [self.grade(prediction, outcome) for prediction, outcome in pairs]
        return PredictionTrackRecord(
            hits=grades.count("hit"),
            misses=grades.count("miss"),
            ungraded=grades.count("ungraded"),
            pending=grades.count("pending"),
        )

    def describe(self, record: PredictionTrackRecord) -> str:
        graded = record.hits + record.misses
        rest = f"{record.ungraded} ungraded (unknown verdict), {record.pending} awaiting an outcome"
        if not graded:
            return f"no graded predictions yet; {rest}"
        return f"{record.hits} hit(s), {record.misses} miss(es) of {graded} graded; {rest}"
