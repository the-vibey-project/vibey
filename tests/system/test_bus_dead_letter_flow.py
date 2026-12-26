# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A dead letter's whole path through the production code (ADR-0056): the reaper parks
it, a person answers the gate, and the full worker's dispatcher settles it. Real
Postgres; the in-memory bus the composition root builds when no broker is configured."""

import os
from pathlib import Path

import asyncpg
import pytest

from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_condition import ReapCondition
from vibey.domain.engine.services.dead_letter import DeadLetter
from vibey.domain.engine.services.reap_verdict import ReapVerdict
from vibey.infrastructure.engine.repositories.postgres_queue_reap_store import (
    PostgresQueueReapStore,
)
from vibey.infrastructure.engine.services.in_memory_bus import InMemoryBus
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider
from vibey.infrastructure.engine.services.scripted_visual_provider import ScriptedVisualProvider
from vibey.infrastructure.engine.services.scripted_work_plan_producer import (
    ScriptedWorkPlanProducer,
)

pytestmark = [pytest.mark.system, pytest.mark.integration]


@pytest.fixture(autouse=True)
async def _use_test_database(monkeypatch: pytest.MonkeyPatch) -> None:
    url = os.environ.get(
        "VIBEY_TEST_DATABASE_URL",
        f"postgresql://{os.environ.get('USER', 'postgres')}@localhost:5432/vibey_test",
    )
    monkeypatch.setenv("VIBEY_PG_URL", url)
    conn = await asyncpg.connect(BootstrapSupport.database_url())
    await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
    await conn.execute("CREATE SCHEMA IF NOT EXISTS public")
    await conn.close()


@pytest.mark.parametrize(("choice", "replayed"), [("replay", True), ("dismiss", False)])
async def test_a_parked_dead_letter_is_settled_by_its_answer(
    tmp_path: Path, choice: str, replayed: bool
) -> None:
    item = DeadLetter(
        queue="vibey.jobs.dlq",
        origin_queue="vibey.jobs",
        reason="rejected",
        body='{"job_id": "x"}',
        message_id="m1",
    )
    verdict = ReapVerdict(
        subject=item.identity,
        queue=item.queue,
        condition=ReapCondition.DEAD_LETTERED,
        measured=1.0,
        threshold=1.0,
        unit="messages",
        action=ReapAction.PARK,
    )
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "dead-letters", tmp_path, max_cycles=3, config={"project": {"name": "dead-letters"}}
        )
        pool = await asyncpg.create_pool(BootstrapSupport.database_url(), min_size=1, max_size=2)
        try:
            job_id = await PostgresQueueReapStore(pool).park_dead_letter(
                project.project_id, item, verdict, origin_owned=True
            )
        finally:
            await pool.close()
        assert job_id is not None

        worker = BootstrapSupport.build_full_worker(
            resources=resources,
            project=project,
            design_provider=ScriptedDesignProvider(),
            visual_provider=ScriptedVisualProvider(),
            decomposer=ScriptedWorkPlanProducer(),
            owner="w",
        )
        # Parked: no worker takes it, and none waits on it.
        assert await worker.run_once(project.project_id) is False

        (gate,) = await resources.gates.open_for_project(project.project_id)
        assert gate.kind == "bus_dead_lettered"
        await resources.gates.answer(gate.gate_id, answer={"choice": choice}, answered_by="op")
        assert await worker.run_once(project.project_id) is True

        job = await resources.jobs.get(job_id)
        assert job is not None and job.state is JobState.SUCCEEDED
        bus = resources.bus.inner
        assert isinstance(bus, InMemoryBus)
        depths = {d.queue: d.ready for d in await bus.depths()}
        assert depths.get("vibey.jobs", 0) == (1 if replayed else 0)
