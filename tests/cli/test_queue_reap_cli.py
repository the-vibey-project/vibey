# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey queue reap`, end to end against real Postgres (ADR-0056)."""

import asyncio
import json
import os
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import asyncpg
import pytest
from typer.testing import CliRunner

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.phase import Phase

pytestmark = pytest.mark.integration
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
PROJECT = UUID("6f1c2a4e-0000-4000-8000-000000000000")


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


async def _seed_expired(repo: Path) -> tuple[UUID, UUID]:
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "reap-proj", repo, max_cycles=5, config={"project": {"name": "reap-proj"}}
        )
        job = await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=1,
                phase=Phase.BUILD,
                kind="build.implement",
                idempotency_key="key-a",
            )
        )
        await resources.jobs.claim(project.project_id, owner="w", lease=timedelta(seconds=-1))
        return project.project_id, job.id


async def _get(job_id: UUID) -> JobRecord | None:
    async with BootstrapSupport.build_app() as resources:
        return await resources.jobs.get(job_id)


def test_a_dry_run_names_the_reap_and_changes_nothing(tmp_path: Path) -> None:
    _, job_id = asyncio.run(_seed_expired(tmp_path))

    result = runner.invoke(Main.app, ["queue", "reap", "--dry-run"])

    assert result.exit_code == 0, result.output
    assert "(dry run: nothing was changed)" in result.output
    assert "reaped (would):" in result.output
    assert f"requeue     lease_expired  {job_id}" in result.output
    assert "note: broker: none configured" in result.output
    job = asyncio.run(_get(job_id))
    assert job is not None and job.state is JobState.LEASED


def test_a_reap_requeues_and_speaks_json(tmp_path: Path) -> None:
    project_id, job_id = asyncio.run(_seed_expired(tmp_path))

    result = runner.invoke(Main.app, ["queue", "reap", "--project", str(project_id), "--json"])

    assert result.exit_code == 0, result.output
    # stdout alone: the reaper's log lines go to stderr, so JSON stays JSON.
    body = json.loads(result.stdout)
    assert body["ok"] is True and body["dry_run"] is False
    (acted,) = body["acted"]
    assert (acted["object"], acted["action"]) == (str(job_id), "requeue")
    job = asyncio.run(_get(job_id))
    assert job is not None and job.state is JobState.READY
    again = runner.invoke(Main.app, ["queue", "reap", "--project", str(project_id)])
    assert again.exit_code == 0
    assert "reaped: nothing" in again.output


def test_reap_with_no_projects_exits_1() -> None:
    result = runner.invoke(Main.app, ["queue", "reap"])
    assert result.exit_code == 1
    assert "no projects found" in result.output
