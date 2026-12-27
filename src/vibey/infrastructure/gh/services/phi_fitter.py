# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""φ fitted from graded runs: `ln(T/T0) = b + Σ_m k_m Z_m` (ADR gh/0005, #1561).

`Z_m` is the sum, over one material's measured coordinates, of `ln φ` at exponent 1. The
pooled exponent `k` is `GradedEstimator`'s line over `ΣZ`; the material exponents are a
ridge fit toward it, never negative, because a shortfall never shortens a run.
`GradedEstimator` has one explanatory variable, so the multi-variable solve is here.

A run is graded when it completed, and its prediction holds measured coordinates and the
duration predicted before dilation, and its outcome holds the duration it took. The fit is
trusted only with enough such runs and a leave-one-out error below that of φ ≡ 1.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace

from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
from vibey.infrastructure.gh.models.phi_fit import PhiFit
from vibey.infrastructure.gh.models.run_outcome import RunOutcome
from vibey.infrastructure.gh.models.sample import Sample
from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.graded_estimator import GradedEstimator
from vibey.infrastructure.gh.services.interfaces.graded_estimator_interface import (
    GradedEstimatorInterface,
)
from vibey.infrastructure.gh.services.interfaces.phi_fitter_interface import PhiFitterInterface


class PhiFitter(PhiFitterInterface):
    """Fits and judges φ. Every constant is configuration (`[estimate.phi]`)."""

    VERSION = "phi-material-ridge-v1"

    def __init__(
        self,
        *,
        min_graded_runs: int = 30,
        min_varied: int = 8,
        ridge: float = 1.0,
        floor: float = 0.1,
        epsilon: float = 0.01,
        estimator: GradedEstimatorInterface | None = None,
    ) -> None:
        self._required = min_graded_runs
        self._min_varied = min_varied
        self._ridge = ridge
        self._floor = floor
        self._epsilon = epsilon
        self._estimator = GradedEstimator(nonnegative=False) if estimator is None else estimator

    @staticmethod
    def dilation(value: float, *, floor: float, epsilon: float, exponent: float = 1.0) -> float:
        """φ of one measured coordinate, the one transform every estimate uses."""
        denominator = max(value - floor, epsilon)
        numerator = max(1.0 - floor, epsilon)
        return float(max(1.0, (numerator / denominator) ** exponent))

    def fit(self, pairs: Sequence[tuple[FeasibilityPrediction, RunOutcome | None]]) -> PhiFit:
        graded = [
            (prediction, outcome)
            for prediction, outcome in pairs
            if outcome is not None
            and outcome.failed_at is None
            and prediction.coordinates
            and prediction.base_seconds is not None
            and outcome.elapsed_seconds is not None
        ]
        found = PhiFit(
            n=len(graded),
            required_n=self._required,
            fitted=False,
            reason=f"{len(graded)} of {self._required} graded runs",
            version=PhiFitter.VERSION,
            floor=self._floor,
            epsilon=self._epsilon,
            ridge=self._ridge,
            min_varied=self._min_varied,
        )
        if len(graded) < self._required:
            return found
        runs = [self._run(prediction, outcome) for prediction, outcome in graded]
        basis = [
            [prediction.run, list(z), y]
            for (prediction, _), (z, y) in zip(graded, runs, strict=True)
        ]
        digest = hashlib.sha256(json.dumps(basis, sort_keys=True).encode()).hexdigest()
        found = replace(found, digest=digest)
        intercept, pooled, exponents = self._solve(runs)
        found = replace(
            found,
            intercept=intercept,
            pooled=pooled,
            exponents=tuple((Feasibility.MATERIALS[m], k) for m, k in exponents),
        )
        if not any(k > 0 for _, k in exponents):
            return self._refused(found, "no material varies enough to earn a positive exponent")
        errors: list[float] = []
        for index, (z, y) in enumerate(runs):
            b, _, others = self._solve(runs[:index] + runs[index + 1 :])
            errors.append((y - b - sum(k * z[m] for m, k in others)) ** 2)
        error = sum(errors) / len(errors)
        unfitted = sum(y * y for _, y in runs) / len(runs)
        found = replace(found, error=error, error_unfitted=unfitted)
        if not error < unfitted:
            return self._refused(
                found, "the leave-one-out error is no lower than with no dilation at all"
            )
        return replace(found, fitted=True, reason=f"fitted from {len(graded)} graded runs")

    @staticmethod
    def _refused(found: PhiFit, why: str) -> PhiFit:
        return replace(found, reason=f"{found.n} of {found.required_n} graded runs, but {why}")

    def _run(
        self, prediction: FeasibilityPrediction, outcome: RunOutcome
    ) -> tuple[tuple[float, ...], float]:
        totals = dict.fromkeys(Feasibility.MATERIALS, 0.0)
        for name, value in prediction.coordinates:
            material = name.partition(".")[0]
            totals[material] += math.log(
                self.dilation(value, floor=self._floor, epsilon=self._epsilon)
            )
        assert prediction.base_seconds is not None and outcome.elapsed_seconds is not None
        ratio = math.log(outcome.elapsed_seconds / prediction.base_seconds)
        return tuple(totals[m] for m in Feasibility.MATERIALS), ratio

    def _solve(
        self, runs: Sequence[tuple[tuple[float, ...], float]]
    ) -> tuple[float, float, list[tuple[int, float]]]:
        """`(b, k, [(material index, k_m), ...])` for these runs."""
        line = self._estimator.fit([Sample(x=sum(z), y=y) for z, y in runs])
        pooled, intercept = line.slope, line.intercept
        if pooled < 0:
            pooled, intercept = 0.0, sum(y for _, y in runs) / len(runs)
        active: list[int] = []
        for m in range(len(Feasibility.MATERIALS)):
            values = Counter(round(z[m], 8) for z, _ in runs)
            if len(runs) - max(values.values()) >= self._min_varied:
                active.append(m)
        if not active:
            return intercept, pooled, []
        while True:
            columns = [[1.0, *(z[m] for m in active)] for z, _ in runs]
            size = len(active) + 1
            matrix = [
                [
                    sum(row[i] * row[j] for row in columns) + (self._ridge if i == j and i else 0.0)
                    for j in range(size)
                ]
                for i in range(size)
            ]
            vector = [
                sum(row[i] * y for row, (_, y) in zip(columns, runs, strict=True))
                + (self._ridge * pooled if i else 0.0)
                for i in range(size)
            ]
            solution = self._gauss(matrix, vector)
            negative = {m for m, k in zip(active, solution[1:], strict=True) if k < 0}
            if not negative:
                return solution[0], pooled, list(zip(active, solution[1:], strict=True))
            active = [m for m in active if m not in negative]

    @staticmethod
    def _gauss(matrix: list[list[float]], vector: list[float]) -> list[float]:
        """Gaussian elimination. The ridge makes the matrix positive definite, so every
        pivot is positive and no row is exchanged."""
        size = len(vector)
        for i in range(size):
            for row in range(i + 1, size):
                factor = matrix[row][i] / matrix[i][i]
                matrix[row] = [a - factor * b for a, b in zip(matrix[row], matrix[i], strict=True)]
                vector[row] -= factor * vector[i]
        solution = [0.0] * size
        for i in reversed(range(size)):
            rest = sum(matrix[i][j] * solution[j] for j in range(i + 1, size))
            solution[i] = (vector[i] - rest) / matrix[i][i]
        return solution
