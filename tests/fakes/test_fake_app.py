# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory app: build_app over fakes that share one queue, one project table and one
ledger, with no PostgreSQL (#425)."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests.fakes.app import InMemoryApp, InMemoryResourcesFactory
from tests.fakes.orm import FakeOrm
from tests.fakes.surface_records import InMemorySurfaceOperationRepository
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry


async def _project(app, tmp_path: Path):  # type: ignore[no-untyped-def]
    return await app.projects.create("demo", tmp_path, max_cycles=3, config={})


def _job(project_id, key: str = "k1") -> EnqueueRequest:  # type: ignore[no-untyped-def]
    return EnqueueRequest(
        project_id=project_id,
        cycle=1,
        phase=Phase.INTAKE,
        kind="intake",
        idempotency_key=key,
    )


async def test_in_memory_factory_wires_one_queue_and_one_ledger() -> None:
    factory = InMemoryResourcesFactory()
    async with InMemoryApp(factory).open_app() as app:
        persistence = factory.persistence
        assert app.jobs is persistence.jobs and app.ledger is persistence.ledger
        assert persistence.jobs.store is persistence.gates.store


async def test_answering_a_gate_wakes_a_waiter_through_the_wired_notifier(tmp_path: Path) -> None:
    async with InMemoryApp().open_app() as app:
        project = await _project(app, tmp_path)
        job = await app.jobs.enqueue(_job(project.project_id))
        await app.jobs.claim(project.project_id, owner="w", lease=timedelta(minutes=1))
        await app.jobs.park(job.id, owner="w")
        gate = await app.gates.raise_gate(
            project.project_id, job.id, HumanGateRequest(kind="question", prompt="?")
        )
        notifier = await app.wakeup.open()
        waiting = asyncio.create_task(
            notifier.wait_for_job_ready(project.project_id, timeout=timedelta(seconds=5))
        )
        await asyncio.sleep(0)
        await app.gate_answers.answer(gate.gate_id, {"choice": "yes"}, by="adam")

        assert await waiting


async def test_the_in_memory_app_hands_out_an_orm_seam_with_no_server() -> None:
    async with InMemoryApp().open_app() as app:
        assert isinstance(app.orm, FakeOrm)


async def test_the_in_memory_app_offers_the_surface_stores() -> None:
    factory = InMemoryResourcesFactory()
    async with InMemoryApp(factory).open_app() as app:
        persistence = factory.persistence
        assert isinstance(app.surface_operations, InMemorySurfaceOperationRepository)
        assert app.surface_operations is persistence.surface_operations
        assert app.surface_dead_letters is persistence.surface_dead_letters

        await persistence.surface_dead_letters.record(_dead_letter())

        assert [row.op_id for row in await app.surface_dead_letters.recent()] == ["op-1"]


def _dead_letter() -> SurfaceDeadLetterEntry:
    return SurfaceDeadLetterEntry(
        surface="email",
        operation="send",
        op_id="op-1",
        request_id="r-1",
        dedupe_key="d-1",
        reason="failed",
        detail="",
        attempts=1,
        delivery_count=1,
        instance="lane-1",
        dead_lettered_at=datetime(2026, 1, 1, tzinfo=UTC),
        request={},
        retained=True,
    )


async def test_in_memory_factory_refuses_a_real_url() -> None:
    with pytest.raises(ValueError, match="in memory"):
        async with InMemoryResourcesFactory().open(  # type: ignore[call-arg]
            "postgresql://localhost/vibey",
            notifications=None,
            telemetry=None,
            reap_thresholds=None,
        ):
            pass


async def test_build_app_over_the_in_memory_factory_yields_a_working_app(tmp_path: Path) -> None:
    async with InMemoryApp().open_app() as app:
        project = await _project(app, tmp_path)
        await app.jobs.enqueue(_job(project.project_id))
        claimed = await app.jobs.claim(project.project_id, owner="w", lease=timedelta(minutes=1))
        assert claimed is not None and claimed.state is JobState.LEASED

        await app.project_budgets.set_caps(project.project_id, max_dollars=5.0)
        found = await app.ledger_search.search(project.project_id, LedgerQuery())
        assert found.events


async def test_the_composition_opens_the_same_app_each_time(tmp_path: Path) -> None:
    app_double = InMemoryApp()
    composition = app_double.composition()
    async with composition.open_app() as first:
        project = await _project(first, tmp_path)
    async with composition.open_app() as second:
        assert await second.projects.get(project.project_id) == project
