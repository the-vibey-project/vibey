# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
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
from vibey.infrastructure.gh.services.feasibility_evaluator import FeasibilityEvaluator
from vibey.infrastructure.gh.services.pipeline import Pipeline
from vibey.infrastructure.gh.services.stage import Stage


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
    assert f"vibey doctor --conformance --record {project_id}" in assessment.first_repair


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
