# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A health check that never answers must not keep a worker from starting."""

import asyncio
from typing import cast
from uuid import uuid4

from tests.fakes.engines import RecordingPreflightHealthService, ScriptedFeasibilityEvaluator
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.services.bounded_preflight import BoundedPreflight
from vibey.application.engine.services.conductor_preflight import ConductorPreflight
from vibey.domain.engine.models.engine_id import EngineId


class _Hangs:
    async def preflight(self) -> PreflightResult:
        await asyncio.Event().wait()  # never answers; the bound cancels it
        raise AssertionError("unreachable")


class _Answers:
    async def preflight(self) -> PreflightResult:
        return PreflightResult(installed=True, version="1", auth_ok=True)


async def test_an_answer_in_time_is_passed_through() -> None:
    assert (await BoundedPreflight.bounded_preflight(_Answers(), timeout=5)).auth_ok is True  # type: ignore[arg-type]


async def test_a_check_that_hangs_is_reported_as_not_checked_and_says_how_to_go_on() -> None:
    result = await BoundedPreflight.bounded_preflight(_Hangs(), timeout=0.05)  # type: ignore[arg-type]

    assert (result.installed, result.auth_ok, result.version) == (False, False, None)
    assert "did not answer in 0.05s" in result.detail
    assert "--engines" in result.detail


async def test_one_hung_engine_does_not_stop_the_others_being_recorded() -> None:
    health = RecordingPreflightHealthService()
    feasibility = ScriptedFeasibilityEvaluator(cast(FeasibilityAssessment, object()))
    preflight = ConductorPreflight(health=health, feasibility=feasibility, timeout=0.05)
    project = uuid4()

    await preflight.run(
        project_id=project,
        adapters={EngineId.CLAUDELOOP: _Hangs(), EngineId.GPTOSSLOOP: _Answers()},  # type: ignore[dict-item]
    )

    recorded = {engine: result for _, engine, result in health.recorded}
    assert recorded[EngineId.GPTOSSLOOP].auth_ok is True
    assert recorded[EngineId.CLAUDELOOP].auth_ok is False
