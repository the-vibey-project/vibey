# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The engine failover's three working seams (ADR-0070): the reaction to a capacity
rejection, the restriction an active failover puts on selection, and the claim-time look
that probes and hands back.

Mirror `engine_failover_coordinator.py`, `engine_failover_guard.py` and
`engine_failover_prober.py` (ADR-0016). Interfaces declare; they never consume.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from uuid import UUID

    from vibey.application.dto import (
        EngineFailoverReaction,
        EngineProbeOutcome,
        FailoverRestriction,
        JobRecord,
    )
    from vibey.domain.capacity import CapacityState
    from vibey.domain.engine import EngineId


@runtime_checkable
class EngineFailoverCoordinatorInterface(Protocol):
    async def on_capacity_rejection(
        self, job: JobRecord, *, engine_id: EngineId, capacity: CapacityState
    ) -> EngineFailoverReaction:
        """What a capacity rejection from `engine_id` on `job` leads to. Records a failover
        only when one is configured, the engine can be probed and the target is switched on;
        never raises for a rejection that is not a failover's business."""
        ...


@runtime_checkable
class EngineFailoverGuardInterface(Protocol):
    async def restriction(self, project_id: UUID) -> FailoverRestriction | None:
        """What selection must honour for this project, or None when no failover is active
        (or failover is switched off)."""
        ...


@runtime_checkable
class EngineFailoverProberInterface(Protocol):
    async def tick(self, project_id: UUID) -> EngineProbeOutcome:
        """One cheap look at the project's active failover: probe the exhausted engine when
        a probe is due, and hand back on an ok probe. Never raises."""
        ...


@dataclass(frozen=True, slots=True)
class EngineFailoverWiring:
    """What the composition root hands a worker: all None is failover switched off."""

    guard: EngineFailoverGuardInterface | None
    prober: EngineFailoverProberInterface | None
    coordinator: EngineFailoverCoordinatorInterface | None


@runtime_checkable
class EngineProbeWorkspaceInterface(Protocol):
    def prepare(self) -> str:
        """The private, empty directory the probe runs in, made ready now (called before
        every probe: what was planted since the last one is not trusted)."""
        ...
