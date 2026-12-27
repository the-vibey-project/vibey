# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.engine_tier import EngineTier


@dataclass(frozen=True, slots=True)
class Candidate:
    engine_id: EngineId
    base_weight: int
    current: int
    order: int
    health_factor: float
    fidelity_factor: float
    cost_factor: float
    affinity_factor: float
    tier: EngineTier = EngineTier.PAID
    # From measured runs (8.g); 1.0 until there is evidence.
    evidence_factor: float = 1.0

    @property
    def effective_weight(self) -> int:
        raw = (
            self.base_weight
            * self.health_factor
            * self.fidelity_factor
            * self.cost_factor
            * self.affinity_factor
            * self.evidence_factor
        )
        if raw <= 0:
            return 0
        # A positive weight must never round down to zero: a half-open
        # probe on a base_weight-1 engine is 1 * 0.25 = 0.25, and round()
        # made it 0 -- so the probe could never fire and the engine stayed
        # open forever (caught by the unattended validation run, where
        # forced rotation then had no candidate left at all).
        return max(1, round(raw))
