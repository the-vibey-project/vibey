# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PredictionLedger` offers: interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.feasibility_prediction import FeasibilityPrediction
    from vibey.infrastructure.gh.models.run_outcome import RunOutcome
    from vibey.infrastructure.gh.models.stage_observation import StageObservation


@runtime_checkable
class PredictionLedgerInterface(Protocol):
    def predict(self, prediction: FeasibilityPrediction, path: Path) -> bool: ...

    def record_outcome(self, outcome: RunOutcome, path: Path) -> bool: ...

    def pairs(self, path: Path) -> tuple[tuple[FeasibilityPrediction, RunOutcome | None], ...]: ...

    def observe(self, observation: StageObservation, path: Path) -> None: ...

    def observed_stages(self, run: str, path: Path) -> tuple[StageObservation, ...]: ...

    def append(self, kind: str, payload: Mapping[str, object], path: Path) -> None: ...
