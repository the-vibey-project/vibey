# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.weighted_candidates import WeightedCandidates
    from vibey.domain.engine.models.dispatch_load import DispatchLoad
    from vibey.domain.engine.models.dispatched_selection import DispatchedSelection
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.job_requirement import JobRequirement
    from vibey.domain.engine.models.selection import Selection


@runtime_checkable
class EngineSelectorInterface(Protocol):
    """The contract of `application/engine_selector.py::EngineSelector`."""

    async def select_engine(
        self,
        project_id: UUID,
        requirement: JobRequirement,
        allow_list: frozenset[EngineId] | None = ...,
        cost_aware: bool = ...,
        affinity_engine: EngineId | None = ...,
    ) -> tuple[EngineId, Selection]:
        """Picks the next engine by SWRR over the eligible, healthy ones.

        Raises `domain.errors.NoEligibleEngine` when none qualify.
        """
        ...

    async def weighted_candidates(
        self,
        project_id: UUID,
        requirement: JobRequirement,
        allow_list: frozenset[EngineId] | None = ...,
        cost_aware: bool = ...,
        affinity_engine: EngineId | None = ...,
    ) -> WeightedCandidates:
        """Every eligible engine as a weighted SWRR candidate, and one `AdapterExclusion`
        for each other pool engine (ADR-0046 §2). Never raises `NoEligibleEngine`."""
        ...

    async def select_from(self, weighted: WeightedCandidates) -> tuple[EngineId, Selection]:
        """SWRR over the candidates, sovereign tier first; saves the cursors.

        Raises `domain.errors.NoEligibleEngine` when there is no candidate.
        """
        ...

    async def select_dispatched(
        self,
        project_id: UUID,
        requirement: JobRequirement,
        *,
        policy: Any,
        load: DispatchLoad,
        allow_list: frozenset[EngineId] | None = ...,
        affinity_engine: EngineId | None = ...,
    ) -> DispatchedSelection:
        """Picks under a hybrid dispatch plan (ADR-0079): local slots first, paid only as
        overflow. Raises `domain.engine_dispatch.SlotHeld` when the job is to wait for a
        local slot, and `NoEligibleEngine` when no engine qualifies."""
        ...
