# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The engine-seam fakes (#404)."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from tests.fakes.engines import (
    FakeEngineHealthRepository,
    FakeRotationCursorRepository,
    RecordingPreflightHealthService,
    ScriptedFeasibilityEvaluator,
    StaticEngineProvider,
)
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.contracts.preflight_result import PreflightResult
from vibey.application.engine.services.engine_health_service import EngineHealthService
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.scripted_engine import ScriptedEngine

_NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _engine(engine_id: EngineId, tmp_path: Path) -> ScriptedEngine:
    return ScriptedEngine(
        descriptor=ClaudeloopLocalDescriptors.by_engine_id()[engine_id], base_dir=tmp_path
    )


def _job(assigned: str | None) -> SimpleNamespace:
    return SimpleNamespace(id=uuid4(), assigned_engine=assigned)


async def test_health_repository_round_trips_and_lists_sorted() -> None:
    project = uuid4()
    service = EngineHealthService(FakeEngineHealthRepository())
    codex = await service.get_or_create(project, EngineId.CODEXLOOP)
    claude = await service.get_or_create(project, EngineId.CLAUDELOOP)
    repository = FakeEngineHealthRepository([codex])

    await repository.upsert(claude)

    assert await repository.get(project, EngineId.CODEXLOOP) == codex
    assert await repository.get(project, "claudeloop") == claude
    assert await repository.get(uuid4(), "claudeloop") is None
    assert await repository.list_for_project(project) == (claude, codex)


async def test_health_repository_keeps_an_engine_id_it_does_not_know() -> None:
    project = uuid4()
    service = EngineHealthService(FakeEngineHealthRepository())
    known = await service.get_or_create(project, EngineId.CLAUDELOOP)
    newer = replace(known, engine_id=UnrecognizedEngineId("newloop"))
    repository = FakeEngineHealthRepository([known, newer])

    assert await repository.get(project, "newloop") == newer
    assert await repository.list_for_project(project) == (known, newer)


async def test_cursor_repository_initialize_is_idempotent() -> None:
    project = uuid4()
    repository = FakeRotationCursorRepository()
    engines = (EngineId.CLAUDELOOP, EngineId.CODEXLOOP)

    first = await repository.initialize_for_project(project, engines)
    moved = await repository.update_many(project, (replace(first[0], current=7),))
    second = await repository.initialize_for_project(project, engines)

    assert [c.engine_id for c in first] == list(engines)
    assert second == (moved[0], first[1])


async def test_static_provider_honours_the_assigned_engine(tmp_path: Path) -> None:
    claude, codex = _engine(EngineId.CLAUDELOOP, tmp_path), _engine(EngineId.CODEXLOOP, tmp_path)
    provider = StaticEngineProvider({EngineId.CLAUDELOOP: claude, EngineId.CODEXLOOP: codex})
    job = _job("codexloop")

    assert await provider.select_for(job) is codex
    assert provider.selections == [(job.id, EngineId.CODEXLOOP)]
    assert provider.pool == frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP})


@pytest.mark.parametrize("assigned", [None, "gptossloop"])
async def test_static_provider_falls_back_to_the_first_pooled_engine(
    tmp_path: Path, assigned: str | None
) -> None:
    claude, codex = _engine(EngineId.CLAUDELOOP, tmp_path), _engine(EngineId.CODEXLOOP, tmp_path)
    provider = StaticEngineProvider({EngineId.CODEXLOOP: codex, EngineId.CLAUDELOOP: claude})

    assert await provider.select_for(_job(assigned)) is claude


async def test_static_provider_with_an_empty_pool_raises() -> None:
    with pytest.raises(LookupError, match="no engine in the pool"):
        await StaticEngineProvider({}).select_for(_job(None))


async def test_preflight_health_service_lists_what_it_recorded() -> None:
    project = uuid4()
    service = RecordingPreflightHealthService()
    ok = PreflightResult(installed=True, version="2", auth_ok=True)
    out = PreflightResult(installed=True, version="1", auth_ok=False)

    await service.record_preflight(project, EngineId.CODEXLOOP, ok)
    await service.record_preflight(project, EngineId.CLAUDELOOP, out)

    claude, codex = await service.list_for_project(project)
    assert service.recorded == [
        (project, EngineId.CODEXLOOP, ok),
        (project, EngineId.CLAUDELOOP, out),
    ]
    assert (codex.version, codex.auth_ok_at, codex.conformance_ok) == ("2", _NOW, False)
    assert claude.auth_ok_at is None
    assert await service.list_for_project(uuid4()) == ()


async def test_preflight_health_service_preserves_a_seeded_conformance_verdict() -> None:
    project = uuid4()
    seeded = await EngineHealthService(FakeEngineHealthRepository()).get_or_create(
        project, EngineId.CLAUDELOOP
    )
    service = RecordingPreflightHealthService(
        [replace(seeded, conformance_ok=True, conformance_at=_NOW, auth_ok_at=_NOW)]
    )

    record = await service.record_preflight(
        project, EngineId.CLAUDELOOP, PreflightResult(installed=True, version="3", auth_ok=False)
    )

    assert (record.version, record.conformance_ok, record.auth_ok_at) == ("3", True, _NOW)


def test_feasibility_evaluator_returns_its_assessment_and_records_the_call() -> None:
    assessment = FeasibilityAssessment(
        status="unknown",
        blocked_at=None,
        first_repair=None,
        confidence=0.5,
        required=6,
        required_measured=3,
    )
    evaluator = ScriptedFeasibilityEvaluator(assessment)
    project = uuid4()

    assert evaluator.evaluate(project_id=project, preflights={}, health_records=()) is assessment
    assert evaluator.calls == [{"project_id": project, "preflights": {}, "health_records": ()}]
