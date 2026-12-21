# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Rotation` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.candidate import Candidate
    from vibey.domain.engine.models.effort import Effort
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.engine_runtime import EngineRuntime
    from vibey.domain.engine.models.job_requirement import JobRequirement
    from vibey.domain.engine.models.selection import Selection
    from vibey.domain.engine.services.interfaces.circuit_interface import CircuitInterface
    from vibey.domain.engine.services.interfaces.engine_descriptor_interface import (
        EngineDescriptorInterface,
    )


@runtime_checkable
class RotationInterface(Protocol):
    @staticmethod
    def eligible(
        runtimes: Sequence[EngineRuntime],
        *,
        requirement: JobRequirement,
        allow_list: frozenset[EngineId] | None = ...,
    ) -> tuple[EngineRuntime, ...]: ...

    @staticmethod
    def rejections(
        runtimes: Sequence[EngineRuntime],
        *,
        requirement: JobRequirement,
        allow_list: frozenset[EngineId] | None = ...,
    ) -> tuple[str, ...]:
        """Why each engine `eligible` turned down, one phrase per engine, in the order given."""
        ...

    @staticmethod
    def preferred_tier(candidates: Sequence[Candidate]) -> tuple[Candidate, ...]:
        """The candidates of the most-preferred tier that can win a round (ADR-0038)."""
        ...

    @staticmethod
    def health_factor(circuit: CircuitInterface) -> float:
        """1.0 closed, 0.25 half-open, 0.0 open; closed decays on recent failures."""
        ...

    @staticmethod
    def fidelity_factor(descriptor: EngineDescriptorInterface, requested: Effort) -> float:
        """1.0 at the requested tier, 0.7 one tier below, 0.5 two or more below."""
        ...

    @staticmethod
    def cost_factor(
        descriptor: EngineDescriptorInterface, *, median_cost: float, enabled: bool
    ) -> float: ...

    @staticmethod
    def affinity_factor(*, holds_warm_session: bool, rotation_forced: bool) -> float:
        """2.0 for a warm session, unless rotation is forced (ADR-0005)."""
        ...

    @staticmethod
    def select(candidates: Sequence[Candidate]) -> Selection:
        """Smooth Weighted Round Robin (nginx's algorithm)."""
        ...
