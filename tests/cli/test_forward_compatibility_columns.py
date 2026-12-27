# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
from dataclasses import replace
from pathlib import Path
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase

runner = CliRunner()


@pytest.fixture
def app() -> InMemoryApp:
    return InMemoryApp()


async def _project_in_a_newer_phase(app: InMemoryApp, repo: Path, phase: str) -> UUID:
    """A project whose row a newer vibey wrote: a phase this one has no name for."""
    async with app.open_app() as resources:
        project = await resources.projects.create("test-proj", repo, max_cycles=3, config={})
    app.factory.persistence.projects.write(replace(project, phase=UnrecognizedPhase(phase)))
    return project.project_id


def test_work_once_raises_wrong_phase_on_unrecognized_phase(
    app: InMemoryApp, tmp_path: Path
) -> None:
    project_id = asyncio.run(_project_in_a_newer_phase(app, tmp_path, "future_phase_cli"))

    res = runner.invoke(
        Main.app,
        ["work", str(project_id), "--provider", "scripted"],
        obj=app.composition(),
    )

    assert res.exit_code == 3
    assert "is unknown; upgrade vibey" in res.output


def test_worker_refuses_project_with_unrecognized_phase(app: InMemoryApp, tmp_path: Path) -> None:
    asyncio.run(_project_in_a_newer_phase(app, tmp_path, "future_phase_cli2"))

    res = runner.invoke(Main.app, ["worker", "--once"], obj=app.composition())
    assert res.exit_code == 1
    assert "refusing to dispatch; upgrade vibey" in res.output
