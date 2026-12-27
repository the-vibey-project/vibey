# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.engine import StoredEngineId
from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class CostReportEntry:
    """Spend per phase and engine. A phase or an engine a newer vibey wrote
    (vibey#287) gets a row of its own under its stored name: money spent is spent,
    whichever vibey knows what the engine is."""

    phase: StoredPhase
    engine_id: StoredEngineId | None
    turns: int
    dollars: float
