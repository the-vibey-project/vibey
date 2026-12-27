# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.domain.engine.models.engine_capacity import EngineCapacity
    from vibey.domain.engine.models.engine_id import EngineId


@runtime_checkable
class EngineHealthServiceInterface(Protocol):
    """The contract of `application/engine_health_service.py::EngineHealthService`.

    Every engine's circuit state is written through here, so this is the seam a
    test substitutes to drive a selector without a database.
    """

    async def get_or_create(self, project_id: UUID, engine_id: EngineId) -> EngineHealthRecord: ...

    async def record_preflight(
        self, project_id: UUID, engine_id: EngineId, preflight: PreflightResult
    ) -> EngineHealthRecord:
        """Worker-startup refresh; preserves the conformance verdict."""
        ...

    async def update_from_preflight(
        self,
        project_id: UUID,
        engine_id: EngineId,
        preflight: PreflightResult,
        conformance_ok: bool,
    ) -> EngineHealthRecord:
        """Doctor's verdict: the only caller allowed to grant conformance."""
        ...

    async def record_capacity_rejection(
        self, project_id: UUID, engine_id: EngineId, capacity_state: EngineCapacity.CapacityState
    ) -> EngineHealthRecord:
        """Opens the circuit and schedules whatever probe the rejection allows.

        `CreditsExhausted` gets `probe_next_at` and never a `resets_at` -- a
        credits balance has no clock, and the database CHECK
        `credits_never_have_a_deadline` enforces it below this seam too.
        """
        ...

    async def record_selection(self, project_id: UUID, engine_id: EngineId) -> EngineHealthRecord:
        """Counts one selection. Spend is not a selection's to report: it is
        only known once the run has happened -- see `record_spend`."""
        ...

    async def record_spend(
        self, project_id: UUID, engine_id: EngineId, cost_usd: float
    ) -> EngineHealthRecord:
        """Adds a finished BUILD session's metered spend to `cost_usd_cycle`.

        The column accumulates across cycles; nothing resets it. Raises
        `ValueError` for a negative or non-finite amount rather than storing
        one.
        """
        ...

    async def record_failure(self, project_id: UUID, engine_id: EngineId) -> EngineHealthRecord:
        """Records one ENGINE-class failure (`domain/job.py::FailureClass`).

        Increments `consecutive_fail` and the failure EWMA. At the configured
        `EngineFailurePolicyInterface` threshold it opens the circuit AND sets
        `probe_next_at`, so the engine half-opens for a probe once that time
        passes rather than staying out of rotation for good. `WORK` and
        `VIBEY` failures are not the engine's fault and never come here.
        """
        ...

    async def record_success(self, project_id: UUID, engine_id: EngineId) -> EngineHealthRecord: ...

    async def list_for_project(self, project_id: UUID) -> tuple[EngineHealthRecord, ...]: ...
