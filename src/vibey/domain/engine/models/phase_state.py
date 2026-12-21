# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.invalid_phase_error import InvalidPhaseError
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase

type StoredPhase = Phase | UnrecognizedPhase


@dataclass(frozen=True, slots=True)
class PhaseState:
    phase: StoredPhase
    cycle: int
    max_cycles: int
    entered_at: datetime

    def __post_init__(self) -> None:
        if self.cycle < 1:
            raise InvalidPhaseError("cycle must be >= 1")
        if self.max_cycles < 1:
            raise InvalidPhaseError("max_cycles must be >= 1")
