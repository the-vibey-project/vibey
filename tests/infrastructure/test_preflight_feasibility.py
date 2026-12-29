# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from vibey.application.engine.contracts.coordinate_reading import CoordinateReading
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.services.interfaces.run_feasibility_evaluator_interface import (
    RunFeasibilityEvaluatorInterface,
)
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.vibey_gh_feasibility_adapter import (
    VibeyGhFeasibilityAdapter,
)
from vibey.infrastructure.gh.models.pipeline_verdict import PipelineVerdict
from vibey.infrastructure.gh.services.feasibility_evaluator import FeasibilityEvaluator
from vibey.infrastructure.gh.services.pipeline import Pipeline
from vibey.infrastructure.gh.services.stage import Stage
from vibey.infrastructure.gh.services.state_vector import StateVector


def _health(
    project_id: UUID,
    engine_id: EngineId,
    *,
    conformant: bool,
) -> EngineHealthRecord:
    return EngineHealthRecord(
        project_id=project_id,
        engine_id=engine_id,
        installed=True,
        version="1",
        conformance_ok=conformant,
        conformance_at=datetime.now(UTC) if conformant else None,
        auth_ok_at=datetime.now(UTC),
        circuit=CircuitState.CLOSED,
        capacity_state=None,
        resets_at=None,
        probe_next_at=None,
        probe_attempt=0,
        consecutive_fail=0,
        ewma_failure=0.0,
        cost_usd_cycle=0.0,
        selected_count=0,
    )


def _preflight(*, installed: bool = True, authenticated: bool = True) -> PreflightResult:
    return PreflightResult(
        installed=installed, version="1" if installed else None, auth_ok=authenticated
    )


def test_adapter_satisfies_the_conductor_port() -> None:
    assert isinstance(VibeyGhFeasibilityAdapter(), RunFeasibilityEvaluatorInterface)


def test_no_installed_engine_is_infeasible_and_names_installation_first() -> None:
    project_id = uuid4()
    assessment = VibeyGhFeasibilityAdapter().evaluate(
        project_id=project_id,
        preflights={
            EngineId.CLAUDELOOP: _preflight(installed=False, authenticated=False),
            EngineId.CODEXLOOP: _preflight(installed=False, authenticated=False),
        },
        health_records=(),
    )

    assert assessment.status == "infeasible"
    assert assessment.blocked_at == "interview"
    assert assessment.first_repair is not None
    assert assessment.first_repair.startswith("software.availability — Install")
    assert "claudeloop, codexloop" in assessment.first_repair


def test_empty_engine_pool_is_a_measured_floor_not_an_exception() -> None:
    assessment = VibeyGhFeasibilityAdapter().evaluate(
        project_id=uuid4(),
        preflights={},
        health_records=(),
    )

    assert assessment.status == "infeasible"
    assert assessment.first_repair is not None
    assert "configured pool is empty" in assessment.first_repair


def test_installed_engine_without_a_health_row_names_conformance_as_the_repair() -> None:
    project_id = uuid4()
    assessment = VibeyGhFeasibilityAdapter().evaluate(
        project_id=project_id,
        preflights={EngineId.CLAUDELOOP: _preflight()},
        health_records=(),
    )

    assert assessment.status == "infeasible"
    assert assessment.first_repair is not None
    assert f"vibey doctor --conformance --record --project {project_id}" in assessment.first_repair


def test_fresh_auth_failure_is_an_agency_shortfall_and_leads_the_repairs() -> None:
    project_id = uuid4()
    assessment = VibeyGhFeasibilityAdapter().evaluate(
        project_id=project_id,
        preflights={EngineId.CLAUDELOOP: _preflight(authenticated=False)},
        health_records=(_health(project_id, EngineId.CLAUDELOOP, conformant=True),),
    )

    assert assessment.status == "infeasible"
    assert assessment.blocked_at == "feature-branch"
    assert assessment.first_repair is not None
    assert assessment.first_repair.startswith("agency.availability — Authenticate")


def test_usable_engine_leaves_unmeasured_coordinates_unknown() -> None:
    project_id = uuid4()
    assessment = VibeyGhFeasibilityAdapter().evaluate(
        project_id=project_id,
        preflights={EngineId.CLAUDELOOP: _preflight()},
        health_records=(_health(project_id, EngineId.CLAUDELOOP, conformant=True),),
    )

    assert assessment.status == "unknown"
    assert assessment.blocked_at is None
    assert assessment.first_repair is None
    assert assessment.required == 6
    assert assessment.required_measured == 2
    assert assessment.confidence == 0.3333


def test_injected_pipeline_can_produce_a_fully_measured_feasible_verdict() -> None:
    project_id = uuid4()
    pipeline = Pipeline(
        (
            Stage.needing(
                "run",
                "one engine-driven run",
                "agent",
                "software",
            ),
        )
    )
    adapter = VibeyGhFeasibilityAdapter(
        operation="run",
        start=None,
        pipeline=pipeline,
        evaluator=FeasibilityEvaluator(),
    )

    assessment = adapter.evaluate(
        project_id=project_id,
        preflights={EngineId.CLAUDELOOP: _preflight()},
        health_records=(_health(project_id, EngineId.CLAUDELOOP, conformant=True),),
    )

    assert assessment.status == "feasible"
    assert assessment.confidence == 1.0
    assert assessment.required == assessment.required_measured == 2


def _with_readings(*readings: CoordinateReading) -> FeasibilityAssessment:
    project_id = uuid4()
    return VibeyGhFeasibilityAdapter().evaluate(
        project_id=project_id,
        preflights={EngineId.CLAUDELOOP: _preflight()},
        health_records=(_health(project_id, EngineId.CLAUDELOOP, conformant=True),),
        readings=readings,
    )


def test_a_probe_reading_fills_its_coordinate() -> None:
    assessment = _with_readings(CoordinateReading("information", "availability", 1.0, "spec"))

    assert assessment.status == "unknown"
    assert assessment.required == 6
    assert assessment.required_measured == 3


def test_a_measured_information_shortfall_blocks_at_interview() -> None:
    assessment = _with_readings(CoordinateReading("information", "availability", 0.0, "no spec"))

    assert assessment.status == "infeasible"
    assert assessment.blocked_at == "interview"
    assert assessment.first_repair is not None
    assert assessment.first_repair.startswith("information.availability — no spec")


def test_the_sweep_outranks_a_probe_on_the_same_coordinate() -> None:
    assessment = _with_readings(CoordinateReading("agent", "availability", 0.0, "probe"))

    assert assessment.status == "unknown"


def test_a_reading_outside_the_vocabulary_is_refused() -> None:
    with pytest.raises(ValueError, match="is not a material"):
        _with_readings(CoordinateReading("weather", "availability", 1.0, "probe"))


class _RecordingEvaluator(FeasibilityEvaluator):
    def __init__(self) -> None:
        super().__init__()
        self.states: list[StateVector] = []

    def evaluate(self, state: StateVector, stages: Sequence[Stage]) -> PipelineVerdict:
        self.states.append(state)
        return super().evaluate(state, stages)


def _measured_state(*records: EngineHealthRecord) -> StateVector:
    evaluator = _RecordingEvaluator()
    VibeyGhFeasibilityAdapter(evaluator=evaluator).evaluate(
        project_id=uuid4(),
        preflights={record.engine_id: _preflight() for record in records},
        health_records=records,
    )
    return evaluator.states[0]


def _agent(engine_id: EngineId, **changes: object) -> EngineHealthRecord:
    return replace(_health(uuid4(), engine_id, conformant=True), **changes)  # type: ignore[arg-type]


def test_agent_load_is_the_share_of_conformant_agents_with_a_closed_circuit() -> None:
    state = _measured_state(
        _agent(EngineId.CLAUDELOOP),
        _agent(EngineId.CODEXLOOP, circuit=CircuitState.OPEN, capacity_state="WindowExhausted"),
    )

    load = state.get("agent", "stability")
    assert load.value == 0.5
    assert "1 of 2" in load.source
    assert "codexloop (WindowExhausted)" in load.source


def test_agent_load_is_full_when_every_circuit_is_closed() -> None:
    load = _measured_state(_agent(EngineId.CLAUDELOOP)).get("agent", "stability")

    assert load.value == 1.0
    assert load.source.endswith("shedding: none")


def test_a_shedding_agent_without_a_capacity_state_names_its_circuit() -> None:
    load = _measured_state(_agent(EngineId.CLAUDELOOP, circuit=CircuitState.OPEN)).get(
        "agent", "stability"
    )

    assert load.value == 0.0
    assert load.source.endswith("shedding: claudeloop (open)")


def test_agent_success_is_selection_weighted() -> None:
    success = _measured_state(
        _agent(EngineId.CLAUDELOOP, selected_count=3, ewma_failure=0.1),
        _agent(EngineId.CODEXLOOP, selected_count=1, ewma_failure=0.5),
    ).get("agent", "reliability")

    assert success.value == 0.8
    assert "4 selection(s)" in success.source


def test_an_agent_that_never_ran_leaves_success_unknown() -> None:
    success = _measured_state(_agent(EngineId.CLAUDELOOP, selected_count=0)).get(
        "agent", "reliability"
    )

    assert success.value is None
    assert success.source.startswith("unmeasured — no conformant agent has run yet")


def test_no_conformant_agent_measures_neither_load_nor_success() -> None:
    state = _measured_state(replace(_agent(EngineId.CLAUDELOOP), conformance_ok=False))

    for prop in ("stability", "reliability"):
        coordinate = state.get("agent", prop)
        assert coordinate.value is None
        assert coordinate.source.startswith("unmeasured — would come from")


def test_exhausted_paid_credit_is_an_agency_shortfall() -> None:
    assessment = VibeyGhFeasibilityAdapter().evaluate(
        project_id=uuid4(),
        preflights={EngineId.CLAUDELOOP: _preflight()},
        health_records=(_agent(EngineId.CLAUDELOOP, capacity_state="CreditsExhausted"),),
    )

    assert assessment.status == "infeasible"
    assert assessment.blocked_at == "feature-branch"
    assert assessment.first_repair is not None
    assert assessment.first_repair.startswith("agency.availability — Fund the paid lane")


def test_a_local_engine_keeps_agency_when_paid_credit_is_gone() -> None:
    assessment = VibeyGhFeasibilityAdapter().evaluate(
        project_id=uuid4(),
        preflights={EngineId.CLAUDELOOP: _preflight(), EngineId.QWENLOOP: _preflight()},
        health_records=(
            _agent(EngineId.CLAUDELOOP, capacity_state="CreditsExhausted"),
            _agent(EngineId.QWENLOOP),
        ),
    )

    assert assessment.status == "unknown"
    assert assessment.first_repair is None


def test_load_and_success_change_no_default_verdict() -> None:
    assessment = VibeyGhFeasibilityAdapter().evaluate(
        project_id=uuid4(),
        preflights={EngineId.CLAUDELOOP: _preflight()},
        health_records=(
            _agent(
                EngineId.CLAUDELOOP,
                circuit=CircuitState.OPEN,
                selected_count=5,
                ewma_failure=1.0,
            ),
        ),
    )

    assert assessment.status == "unknown"
    assert assessment.required_measured == 2
