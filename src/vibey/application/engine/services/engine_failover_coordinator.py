# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A paid engine's capacity rejection, as an engine failover's business (ADR-0070).

`RotationRecordingHandler` opens the engine's circuit on a capacity Defer, which is what
makes the next claim rotate. This class is what it asks, through an optional collaborator,
whether that rejection should also fail the project over to the sovereign engine:

- **Only when it can.** `[failover] enabled`, an engine a probe can speak for (the default
  `probe_argv` probes Claude Code, so a probe is evidence only for claudeloop -- 10.f), and
  a target that is in the worker's pool. A target the operator never switched on is never
  started on a failure (12.d); the rejection falls through to today's rotation and the
  reason is said at info, once per rejection.
- **Through the service.** `EngineFailoverService.fail_over` decides, runs the no-loss
  gate and records a trusted `EngineFailedOver`. This class only builds its gate inputs
  (`FailoverHandoffGate`) and says what the decision means for the job: a failover that is
  recorded, already active or not a capacity rejection leaves the job's Defer alone; a gate
  that ended in HUMAN replaces it with a human gate (never a worker blocked on a person).
"""

from __future__ import annotations

from vibey.application.engine.contracts.engine_failover_reaction import EngineFailoverReaction
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.engine_selection import EngineSelection
from vibey.application.engine.services.interfaces.engine_failover_coordinator_interface import (
    EngineFailoverCoordinatorInterface,
)
from vibey.application.engine.services.interfaces.engine_failover_service_interface import (
    EngineFailoverServiceInterface,
)
from vibey.application.engine.services.interfaces.failover_handoff_gate_interface import (
    FailoverHandoffGateInterface,
)
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failover_settings import FailoverSettings
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.services.engine import Engine


class EngineFailoverCoordinator(EngineFailoverCoordinatorInterface):
    """Declared by `interfaces/engine_failover_coordinator_interface.py`."""

    FAILOVER_GATE_KIND = "failover_gate_failed"

    def __init__(
        self,
        *,
        service: EngineFailoverServiceInterface,
        settings: FailoverSettings,
        gate: FailoverHandoffGateInterface,
        pool: frozenset[EngineId],
        probeable: frozenset[EngineId],
        logger: LoggerInterface | None = None,
    ) -> None:
        self._service = service
        self._settings = settings
        self._gate = gate
        self._pool = pool
        self._probeable = probeable
        self._logger = logger

    async def on_capacity_rejection(
        self, job: JobRecord, *, engine_id: EngineId, capacity: EngineCapacity.CapacityState
    ) -> EngineFailoverReaction:
        if not self._settings.enabled or engine_id not in self._probeable:
            return EngineFailoverReaction("none")
        target = Engine.engine_id_parser().known(self._settings.target_engine)
        if target is None or target not in self._pool:
            return self._skipped(engine_id)
        requirement = EngineSelection.selection_inputs_for_job(job, pool=self._pool).requirement
        decision = await self._gate.run(
            job.project_id,
            lambda materials: self._service.fail_over(
                job.project_id,
                from_engine=engine_id,
                capacity=capacity,
                requirement=requirement,
                producer=materials.producer,
                ref=materials.ref,
                budget=materials.budget,
            ),
        )
        if decision.result == "failed_over":
            return EngineFailoverReaction("failed_over", f"continuing on {target.value}")
        if decision.result == "already":
            return EngineFailoverReaction("already")
        if decision.result == "parked":
            return EngineFailoverReaction(
                "parked", gate=self._gate_request(engine_id, target, decision.gate)
            )
        return EngineFailoverReaction("none")

    def _skipped(self, engine_id: EngineId) -> EngineFailoverReaction:
        detail = (
            f"{engine_id.value} is out of capacity, but the failover target "
            f"{self._settings.target_engine!r} is not switched on in this worker's pool "
            f"({', '.join(sorted(engine.value for engine in self._pool))}); rotation continues "
            "as before and no failover is recorded"
        )
        if self._logger is not None:
            self._logger.info(
                "engine_failover.skipped",
                engine=engine_id.value,
                target=self._settings.target_engine,
                reason=detail,
            )
        return EngineFailoverReaction("skipped", detail)

    @staticmethod
    def _gate_request(
        engine_id: EngineId, target: EngineId, gate: GateResult | None
    ) -> HumanGateRequest:
        violations = (
            "; ".join(v.detail for v in gate.violations) if gate is not None else ""
        ) or "unknown"
        return HumanGateRequest(
            kind=EngineFailoverCoordinator.FAILOVER_GATE_KIND,
            prompt=(
                f"{engine_id.value} is out of capacity and the project would fail over to "
                f"{target.value}, but the no-loss gate failed even in full-transcript mode: "
                f"{violations}. How should the failover proceed?"
            ),
        )
