# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.coordinate_reading import CoordinateReading
    from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
    from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class RunFeasibilityEvaluatorInterface(Protocol):
    """Projects fresh engine evidence into a whole-path feasibility verdict."""

    def evaluate(
        self,
        *,
        project_id: UUID,
        preflights: Mapping[EngineId, PreflightResult],
        health_records: Sequence[EngineHealthRecord],
        readings: Sequence[CoordinateReading] = (),
    ) -> FeasibilityAssessment:
        """Return only conclusions supported by the supplied measurements.

        Readings fill coordinates the sweep does not measure; the sweep's own
        measurement of a coordinate wins.
        """
        ...
