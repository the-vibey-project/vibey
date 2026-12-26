# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from tests.fakes.engines import RecordingPreflightHealthService, ScriptedFeasibilityEvaluator
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.feasibility_assessment import (
    FeasibilityAssessment,
)
from vibey.application.engine.contracts.startup_preflight_report import (
    StartupPreflightReport,
)
from vibey.application.engine.services.conductor_preflight import ConductorPreflight
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine


def _health(project_id: UUID, engine_id: EngineId, *, conformant: bool) -> EngineHealthRecord:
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


async def test_conductor_preflight_refreshes_health_then_evaluates_the_same_evidence(
    tmp_path: Path,
) -> None:
    project_id = uuid4()
    descriptors = ClaudeloopLocalDescriptors.by_engine_id()
    adapters = {
        engine_id: ScriptedEngine(descriptor=descriptors[engine_id], base_dir=tmp_path)
        for engine_id in (EngineId.CLAUDELOOP, EngineId.CODEXLOOP)
    }
    preflights = {engine_id: await adapter.preflight() for engine_id, adapter in adapters.items()}
    health = RecordingPreflightHealthService(
        [
            _health(project_id, EngineId.CLAUDELOOP, conformant=True),
            _health(project_id, EngineId.CODEXLOOP, conformant=False),
        ]
    )
    assessment = FeasibilityAssessment(
        status="unknown",
        blocked_at=None,
        first_repair=None,
        confidence=0.5,
        required=6,
        required_measured=3,
    )
    feasibility = ScriptedFeasibilityEvaluator(assessment)

    preflight = ConductorPreflight(health=health, feasibility=feasibility)
    report = await preflight.run(project_id=project_id, adapters=adapters)

    assert {(p, e): r for p, e, r in health.recorded} == {
        (project_id, engine_id): result for engine_id, result in preflights.items()
    }
    assert len(health.recorded) == 2
    assert feasibility.calls == [
        {
            "project_id": project_id,
            "preflights": preflights,
            "health_records": await health.list_for_project(project_id),
            "readings": (),
        }
    ]
    assert report.ineligible_engines == (EngineId.CODEXLOOP,)
    assert report.feasibility is assessment
    assert isinstance(report, StartupPreflightReport)
