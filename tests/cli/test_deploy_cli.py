# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
from pathlib import Path
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.application.test_deploy_execute_handler import _sample_spec
from tests.cli import ops_support as ops
from tests.fakes.app import InMemoryApp
from vibey.cli.engine.controllers.main import Main
from vibey.infrastructure.engine.repositories.file_deployment_state_repository import (
    FileDeploymentStateRepository,
)

# Typer force-enables rich ANSI styling whenever GITHUB_ACTIONS is set
# (typer/rich_utils.py), which CI always has and a local shell never does.
# That embeds escape codes inside option names, breaking plain substring
# checks against --help output -- disable it the way Typer itself exposes.
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


def test_deploy_help_shows_subcommands() -> None:
    result = runner.invoke(Main.app, ["deploy", "--help"])
    assert result.exit_code == 0
    assert "status" in result.output
    assert "inspect" in result.output
    assert "plan" in result.output
    assert "cancel" in result.output
    assert "rollback" in result.output


def test_deploy_no_subcommand_shows_help() -> None:
    result = runner.invoke(Main.app, ["deploy"])
    assert result.exit_code == 0
    assert "deploy" in result.output.lower()


@pytest.fixture
def app() -> InMemoryApp:
    return InMemoryApp()


async def _seed_deploy_project(app: InMemoryApp, tmp_path: Path) -> UUID:
    async with app.open_app() as resources:
        return await ops.seed_deploy_project_in(resources, tmp_path)


def test_deploy_status_cli(app: InMemoryApp, tmp_path: Path) -> None:
    proj_id = asyncio.run(_seed_deploy_project(app, tmp_path))
    res = ops.invoke(app, ["deploy", "status", str(proj_id)])
    assert res.exit_code == 0
    assert "DEPLOY_EXECUTE" in res.output
    assert "https://deploy-cli-proj.azurecontainerapps.io" in res.output


def test_deploy_inspect_cli(app: InMemoryApp, tmp_path: Path) -> None:
    proj_id = asyncio.run(_seed_deploy_project(app, tmp_path))
    res = ops.invoke(app, ["deploy", "inspect", str(proj_id)])
    assert res.exit_code == 0
    assert "spec_id" in res.output or "scope_digest" in res.output


def test_deploy_plan_cli(app: InMemoryApp, tmp_path: Path) -> None:
    proj_id = asyncio.run(_seed_deploy_project(app, tmp_path))
    asyncio.run(FileDeploymentStateRepository(tmp_path).save_spec(proj_id, _sample_spec()))
    res = ops.invoke(app, ["deploy", "plan", str(proj_id)])
    assert res.exit_code == 0
    assert "Plan Evaluation" in res.output or "safe" in res.output.lower()


def test_deploy_cancel_cli(app: InMemoryApp, tmp_path: Path) -> None:
    proj_id = asyncio.run(_seed_deploy_project(app, tmp_path))
    res = ops.invoke(app, ["deploy", "cancel", str(proj_id)])
    assert res.exit_code == 0
    assert "cancel requested" in res.output


def test_deploy_rollback_cli(app: InMemoryApp, tmp_path: Path) -> None:
    proj_id = asyncio.run(_seed_deploy_project(app, tmp_path))
    res = ops.invoke(app, ["deploy", "rollback", str(proj_id)])
    assert res.exit_code == 3
    assert "deploy_review" in res.output
