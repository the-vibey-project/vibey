# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import os
from pathlib import Path

import asyncpg
import pytest
from typer.testing import CliRunner

from tests.db_roles import TestDatabaseRoles
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.wrong_phase import WrongPhase

pytestmark = pytest.mark.integration

runner = CliRunner()


@pytest.fixture(autouse=True)
def _migrated_and_granted() -> None:
    asyncio.run(
        TestDatabaseRoles.from_environ(os.environ).restore(
            os.environ["VIBEY_TEST_DATABASE_URL"], BootstrapSupport.migrations_dir()
        )
    )


@pytest.mark.asyncio
async def test_work_once_raises_wrong_phase_on_unrecognized_phase(tmp_path: Path) -> None:
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "test-proj-work-once", tmp_path, max_cycles=3, config={}
        )
        # ALTER TYPE is the owner's (ADR-0055); the application role may not.
        conn = await asyncpg.connect(os.environ["VIBEY_TEST_DATABASE_URL"])
        try:
            await conn.execute("ALTER TYPE phase ADD VALUE IF NOT EXISTS 'future_phase_cli'")
            await conn.execute(
                "UPDATE project SET phase = 'future_phase_cli'::phase WHERE id = $1",
                project.project_id,
            )
        finally:
            await conn.close()

    with pytest.raises(WrongPhase, match="is unknown; upgrade vibey"):
        await Main._work_once(project.project_id, "scripted", 10, 10.0)


def test_worker_refuses_project_with_unrecognized_phase(tmp_path: Path) -> None:
    async def seed():
        async with BootstrapSupport.build_app() as resources:
            project = await resources.projects.create(
                "test-proj-worker", tmp_path, max_cycles=3, config={}
            )
            conn = await asyncpg.connect(os.environ["VIBEY_TEST_DATABASE_URL"])
            try:
                await conn.execute("ALTER TYPE phase ADD VALUE IF NOT EXISTS 'future_phase_cli2'")
                await conn.execute(
                    "UPDATE project SET phase = 'future_phase_cli2'::phase WHERE id = $1",
                    project.project_id,
                )
            finally:
                await conn.close()
            return project.project_id

    asyncio.run(seed())

    res = runner.invoke(Main.app, ["worker", "--once"])
    assert res.exit_code == 1
    assert "refusing to dispatch; upgrade vibey" in res.output
