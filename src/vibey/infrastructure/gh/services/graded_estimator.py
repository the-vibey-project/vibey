# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.infrastructure.gh.models.estimation import Estimation
from vibey.infrastructure.gh.models.grade import Grade
from vibey.infrastructure.gh.models.prediction import Prediction
from vibey.infrastructure.gh.models.sample import Sample
from vibey.infrastructure.gh.models.track_record import TrackRecord
from vibey.infrastructure.gh.services.interfaces.graded_estimator_interface import (
    GradedEstimatorInterface,
)
from vibey.infrastructure.gh.services.linear_fit import LinearFit


class GradedEstimator(GradedEstimatorInterface):
    """The one estimator: least squares with the fit calculus's refusals, then grading.

    `nonnegative` keeps the refusal of negative fits, and is on by default because every
    quantity this family estimates -- a duration, a cost -- cannot go below zero. A caller
    estimating something that legitimately can passes `False` (ADR-0018).
    """

    def __init__(self, *, nonnegative: bool = True) -> None:
        self._nonnegative = nonnegative

    def fit(self, samples: Sequence[Sample]) -> LinearFit:
        # The arithmetic below is `vibey.infrastructure.gh.fit.estimate_from`'s, moved rather than
        # rewritten: the same sums in the same order, so the fit calculus that now wraps
        # this gets bit-identical constants (test_estimation pins it against a verbatim
        # copy of the original).
        if not samples:
            return LinearFit(
                intercept=0.0,
                slope=0.0,
                n=0,
                basis=Estimation.BASIS_NONE,
                reason=Estimation._NO_SAMPLES,
            )
        xs = [s.x for s in samples]
        ys = [s.y for s in samples]
        n = len(samples)
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n
        var_x = sum((x - mean_x) ** 2 for x in xs)
        if var_x > 0:
            slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=False)) / var_x
            intercept = mean_y - slope * mean_x
            basis, reason = Estimation.BASIS_LINEAR, Estimation._LEAST_SQUARES
        else:
            slope, intercept = 0.0, mean_y
            basis, reason = Estimation.BASIS_MEAN, Estimation._ONE_X
        if self._nonnegative and (intercept < 0 or slope < 0):
            slope, intercept = 0.0, mean_y
            basis, reason = Estimation.BASIS_MEAN, Estimation._NEGATIVE
        return LinearFit(intercept=intercept, slope=slope, n=n, basis=basis, reason=reason)

    def predict(self, samples: Sequence[Sample], x: float = 0.0) -> Prediction:
        line = self.fit(samples)
        value = line.at(x) if line.n else None
        return Prediction(value=value, x=x, basis=line.basis, n=line.n, reason=line.reason)

    def grade(self, prediction: Prediction, actual: float) -> Grade:
        return Grade(
            predicted=prediction.value, actual=actual, basis=prediction.basis, n=prediction.n
        )

    def track_record(self, grades: Sequence[Grade]) -> TrackRecord:
        errors = [g.error for g in grades if g.error is not None]
        if not errors:
            return TrackRecord(graded=0, ungraded=len(grades), mean_error=None, mean_abs_error=None)
        return TrackRecord(
            graded=len(errors),
            ungraded=len(grades) - len(errors),
            mean_error=sum(errors) / len(errors),
            mean_abs_error=sum(abs(e) for e in errors) / len(errors),
        )
