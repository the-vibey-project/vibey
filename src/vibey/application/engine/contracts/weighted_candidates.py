# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.adapter_exclusion import AdapterExclusion
from vibey.domain.engine.models.candidate import Candidate


@dataclass(frozen=True, slots=True)
class WeightedCandidates:
    """One BUILD selection's outer-layer inputs (ADR-0046 §2): every eligible engine as an
    SWRR candidate with its effective weight, and every other pool engine with the reason it
    is not one. ``rejections`` are the same facts as the phrases `NoEligibleEngine` is raised
    with. ``EngineSelector.weighted_candidates`` builds it and ``select_from`` picks from it."""

    project_id: UUID
    candidates: tuple[Candidate, ...]
    exclusions: tuple[AdapterExclusion, ...]
    rejections: tuple[str, ...] = ()
    lasting: bool = False
