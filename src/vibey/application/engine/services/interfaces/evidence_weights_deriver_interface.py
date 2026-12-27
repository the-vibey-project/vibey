# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each engine's evidence factor, derived from what its runs measured (8.g)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class EvidenceWeightsDeriverInterface(Protocol):
    async def factors(
        self, project_id: UUID, engines: Sequence[EngineId]
    ) -> Mapping[EngineId, float]:
        """One factor per engine, 1.0 where the evidence supports no other.

        A factor other than 1.0 is returned only when the project's ledger holds the
        derivation it came from.
        """
        ...
