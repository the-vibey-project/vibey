# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `EvidenceWeighting` offers: interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_evidence import EngineEvidence
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class EvidenceWeightingInterface(Protocol):
    def factors(self, evidence: Sequence[EngineEvidence]) -> Mapping[EngineId, float]:
        """One factor per engine, in input order."""
        ...
