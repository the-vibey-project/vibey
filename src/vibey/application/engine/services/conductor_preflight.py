# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The conductor's one startup preflight: refresh health, then judge feasibility."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from uuid import UUID

from vibey.application.engine.contracts.coordinate_reading import CoordinateReading
from vibey.application.engine.contracts.startup_preflight_report import StartupPreflightReport
from vibey.application.engine.services.bounded_preflight import BoundedPreflight
from vibey.application.engine.services.interfaces.conductor_preflight_interface import (
    ConductorPreflightInterface,
)
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.application.engine.services.interfaces.feasibility_probe_interface import (
    FeasibilityProbeInterface,
)
from vibey.application.engine.services.interfaces.preflight_health_service_interface import (
    PreflightHealthServiceInterface,
)
from vibey.application.engine.services.interfaces.run_feasibility_evaluator_interface import (
    RunFeasibilityEvaluatorInterface,
)
from vibey.domain.engine.models.engine_id import EngineId


class ConductorPreflight(ConductorPreflightInterface):
    """Runs every engine probe concurrently and evaluates the resulting state.

    Conformance remains doctor's grant: startup refreshes installed/version/auth
    without forging it, then tells the feasibility adapter which engines still
    cannot take engine-driven work.
    """

    def __init__(
        self,
        *,
        health: PreflightHealthServiceInterface,
        feasibility: RunFeasibilityEvaluatorInterface,
        timeout: float = BoundedPreflight.DEFAULT_PREFLIGHT_TIMEOUT_SECONDS,
        probes: Sequence[FeasibilityProbeInterface] = (),
    ) -> None:
        self._health = health
        self._feasibility = feasibility
        self._timeout = timeout
        self._probes = tuple(probes)

    async def run(
        self,
        *,
        project_id: UUID,
        adapters: Mapping[EngineId, EngineAdapterInterface],
    ) -> StartupPreflightReport:
        engine_ids = tuple(adapters)
        results = await asyncio.gather(
            *(
                BoundedPreflight.bounded_preflight(adapters[engine_id], timeout=self._timeout)
                for engine_id in engine_ids
            )
        )
        preflights = dict(zip(engine_ids, results, strict=True))
        for engine_id, result in preflights.items():
            await self._health.record_preflight(project_id, engine_id, result)

        records = await self._health.list_for_project(project_id)
        readings: list[CoordinateReading] = []
        for probe in self._probes:
            readings.extend(await probe.read(project_id))
        by_id = {record.engine_id.value: record for record in records}
        ineligible = tuple(
            engine_id
            for engine_id in engine_ids
            if engine_id.value not in by_id or not by_id[engine_id.value].conformance_ok
        )
        feasibility = self._feasibility.evaluate(
            project_id=project_id,
            preflights=preflights,
            health_records=records,
            readings=tuple(readings),
        )
        return StartupPreflightReport(
            ineligible_engines=ineligible,
            feasibility=feasibility,
        )
