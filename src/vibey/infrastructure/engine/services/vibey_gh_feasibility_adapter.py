# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Adapter from conductor preflight evidence to vibey-gh's feasibility calculus.

The family already ships the eighteen-coordinate, three-valued evaluator for
#134.  This module is the outer-layer bridge required by ADR-0017: root
application code sees its own port and DTO, while only infrastructure imports
the absorbed tenant.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from vibey.application.engine.contracts.coordinate_reading import CoordinateReading
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.services.interfaces.run_feasibility_evaluator_interface import (
    RunFeasibilityEvaluatorInterface,
)
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.interfaces.vibey_gh_feasibility_adapter_interface import (
    VibeyGhFeasibilityAdapterInterface,
)
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.feasibility import Feasibility
from vibey.infrastructure.gh.services.feasibility_evaluator import FeasibilityEvaluator
from vibey.infrastructure.gh.services.interfaces.feasibility_evaluator_interface import (
    FeasibilityEvaluatorInterface,
)
from vibey.infrastructure.gh.services.interfaces.pipeline_interface import PipelineInterface
from vibey.infrastructure.gh.services.pipeline import Pipeline
from vibey.infrastructure.gh.services.state_vector import StateVector


class VibeyGhFeasibilityAdapter(
    VibeyGhFeasibilityAdapterInterface, RunFeasibilityEvaluatorInterface
):
    """Judges the full default path using only facts the engine sweep measured.

    The worker has already been installed, so its default path begins at
    ``interview`` and runs through ``main-validation``.  Both endpoints and
    both collaborators are injectable for adopters with a different pipeline.
    """

    _STATUS = {
        Feasibility.YES: "feasible",
        Feasibility.NO: "infeasible",
        Feasibility.UNKNOWN: "unknown",
    }
    # The capacity_state text `EngineHealthService.record_capacity_rejection` writes.
    _CREDITS_EXHAUSTED = "CreditsExhausted"

    def __init__(
        self,
        *,
        operation: str = "main-validation",
        start: str | None = "interview",
        pipeline: PipelineInterface | None = None,
        evaluator: FeasibilityEvaluatorInterface | None = None,
    ) -> None:
        self._pipeline = Pipeline() if pipeline is None else pipeline
        self._evaluator = FeasibilityEvaluator() if evaluator is None else evaluator
        self._stages = self._pipeline.path(operation, start)

    def evaluate(
        self,
        *,
        project_id: UUID,
        preflights: Mapping[EngineId, PreflightResult],
        health_records: Sequence[EngineHealthRecord],
        readings: Sequence[CoordinateReading] = (),
    ) -> FeasibilityAssessment:
        records = {record.engine_id.value: record for record in health_records}
        installed = tuple(engine_id for engine_id, result in preflights.items() if result.installed)
        conformant = tuple(
            engine_id
            for engine_id in installed
            if (record := records.get(engine_id.value)) is not None and record.conformance_ok
        )
        authenticated = tuple(
            engine_id for engine_id in conformant if preflights[engine_id].auth_ok
        )

        # Probe readings come first: with_measurements keeps the later reading of a
        # coordinate, so the sweep's own measurement wins.
        measurements = [
            *(Coordinate(r.material, r.prop, r.value, r.source) for r in readings),
            Coordinate(
                "software",
                "availability",
                float(bool(installed)),
                self._software_source(preflights, installed),
            ),
            Coordinate(
                "agent",
                "availability",
                float(bool(conformant)),
                self._agent_source(project_id, preflights, installed, conformant),
            ),
        ]
        if conformant:
            measurements.append(self._agent_load(conformant, records))
            measurements.append(self._agent_success(conformant, records))
        # Authentication is measured agency: permission to use an agent.  A passing
        # engine auth probe does NOT prove merge rights or token scopes, so success
        # leaves agency unknown.  Failure, however, proves one necessary permission
        # is absent and is therefore a real shortfall rather than an unknown.
        if conformant and not authenticated:
            measurements.append(
                Coordinate(
                    "agency",
                    "availability",
                    0.0,
                    f"Authenticate at least one conformant engine: {self._names(conformant)}.",
                )
            )
        elif authenticated and all(
            records[engine_id.value].capacity_state == self._CREDITS_EXHAUSTED
            for engine_id in authenticated
        ):
            measurements.append(
                Coordinate(
                    "agency",
                    "availability",
                    0.0,
                    "Fund the paid lane or enable a local engine: paid credit is exhausted on "
                    f"every authenticated engine: {self._names(authenticated)}.",
                )
            )

        state = StateVector.unknown().with_measurements(measurements)
        verdict = self._evaluator.evaluate(state, self._stages)
        first = verdict.shortfalls[0] if verdict.shortfalls else None
        return FeasibilityAssessment(
            status=VibeyGhFeasibilityAdapter._STATUS[verdict.verdict],
            blocked_at=verdict.blocked_at,
            first_repair=None if first is None else f"{first.name} — {first.source}",
            confidence=verdict.confidence,
            required=verdict.required,
            required_measured=verdict.required_measured,
        )

    def _agent_load(
        self,
        conformant: Sequence[EngineId],
        records: Mapping[str, EngineHealthRecord],
    ) -> Coordinate:
        """The share of conformant agents whose circuit is closed.

        The breaker summarises each engine's recent failure and capacity series,
        so this reads a series rather than one reading (#134 scope 2).
        """
        shedding = sorted(
            (
                engine_id
                for engine_id in conformant
                if records[engine_id.value].circuit is not CircuitState.CLOSED
            ),
            key=lambda engine_id: engine_id.value,
        )
        taking = len(conformant) - len(shedding)
        detail = "; ".join(
            f"{engine_id.value} "
            f"({records[engine_id.value].capacity_state or records[engine_id.value].circuit.value})"
            for engine_id in shedding
        )
        return Coordinate(
            "agent",
            "stability",
            round(taking / len(conformant), 4),
            f"{taking} of {len(conformant)} conformant agent(s) take load (circuit closed); "
            f"shedding: {detail or 'none'}",
        )

    def _agent_success(
        self,
        conformant: Sequence[EngineId],
        records: Mapping[str, EngineHealthRecord],
    ) -> Coordinate:
        """The selection-weighted success rate, or unknown when nothing has run.

        Rotation spreads work by selection, so the expected success of the pool is
        the selection-weighted mean. No history is unknown, not perfect (10.f).
        """
        ran = tuple(
            engine_id for engine_id in conformant if records[engine_id.value].selected_count > 0
        )
        if not ran:
            return Coordinate(
                "agent",
                "reliability",
                None,
                "unmeasured — no conformant agent has run yet "
                f"(selected_count is 0 for {self._names(conformant)})",
            )
        selections = sum(records[engine_id.value].selected_count for engine_id in ran)
        rate = (
            sum(
                records[engine_id.value].selected_count
                * (1.0 - records[engine_id.value].ewma_failure)
                for engine_id in ran
            )
            / selections
        )
        return Coordinate(
            "agent",
            "reliability",
            round(rate, 4),
            f"selection-weighted success rate 1 - ewma_failure over {selections} "
            f"selection(s) of {self._names(ran)}",
        )

    @staticmethod
    def _names(engine_ids: Sequence[EngineId]) -> str:
        return ", ".join(sorted(engine_id.value for engine_id in engine_ids))

    def _software_source(
        self,
        preflights: Mapping[EngineId, PreflightResult],
        installed: Sequence[EngineId],
    ) -> str:
        if installed:
            return f"fresh preflight found installed engine(s): {self._names(installed)}"
        return (
            "Install at least one configured engine: "
            f"{self._names(tuple(preflights)) or 'the configured pool is empty'}."
        )

    def _agent_source(
        self,
        project_id: UUID,
        preflights: Mapping[EngineId, PreflightResult],
        installed: Sequence[EngineId],
        conformant: Sequence[EngineId],
    ) -> str:
        if conformant:
            return f"recorded conformance for agent(s): {self._names(conformant)}"
        if installed:
            return (
                "Run `vibey doctor --conformance --record --project "
                f"{project_id}` for at least one installed engine: {self._names(installed)}."
            )
        return (
            "Install at least one configured engine: "
            f"{self._names(tuple(preflights)) or 'the configured pool is empty'}."
        )
