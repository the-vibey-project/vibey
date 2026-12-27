# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The worker's synthesized deployment spec follows the project's stored `[deploy]` table."""

import asyncio
import os
from pathlib import Path
from typing import Any

import asyncpg
import pytest

from tests.db_roles import TestDatabaseRoles
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.domain.engine.models.deploy_config import DeployConfig
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider
from vibey.infrastructure.engine.services.scripted_visual_provider import ScriptedVisualProvider
from vibey.infrastructure.engine.services.scripted_work_plan_producer import (
    ScriptedWorkPlanProducer,
)

pytestmark = [pytest.mark.system, pytest.mark.integration]
ROLES = TestDatabaseRoles.from_environ(os.environ)


@pytest.fixture(autouse=True)
def _an_empty_schema_the_application_role_runs_on(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = os.environ["VIBEY_TEST_DATABASE_URL"]

    async def fresh() -> None:
        conn = await asyncpg.connect(owner)
        try:
            await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
            await conn.execute("CREATE SCHEMA public")
        finally:
            await conn.close()
        await ROLES.restore(owner, BootstrapSupport.migrations_dir())

    asyncio.run(fresh())
    monkeypatch.setenv("VIBEY_PG_URL", ROLES.app_dsn(owner))


@pytest.mark.parametrize(
    ("stored", "declared", "expected"),
    [
        ({"deploy": {"target": "azure"}}, None, DeployConfig(target="azure", iac="bicep")),
        ({}, None, DeployConfig()),
        ({}, DeployConfig(target="azure", iac="arm"), DeployConfig(target="azure", iac="arm")),
    ],
)
async def test_synthesis_is_given_the_projects_deploy_table(
    tmp_path: Path,
    stored: dict[str, Any],
    declared: DeployConfig | None,
    expected: DeployConfig,
) -> None:
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create("wired", tmp_path, max_cycles=3, config=stored)
        worker = BootstrapSupport.build_full_worker(
            resources=resources,
            project=project,
            design_provider=ScriptedDesignProvider(),
            visual_provider=ScriptedVisualProvider(),
            decomposer=ScriptedWorkPlanProducer(),
            owner="deploy-wiring",
            engine_adapters={},
            deploy=declared,
        )
        synthesize = worker._handler._handlers["deploy.synthesize"]  # type: ignore[attr-defined]

    assert synthesize._deploy == expected
