# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`build_app` wires the information probe into the startup preflight (#788)."""

from pathlib import Path
from uuid import UUID

from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.startup_preflight_report import StartupPreflightReport
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.design_spec import DesignSpec

_CONFIG = Config.load_config_from_string(
    '[project]\nname = "w"\n[secrets]\nrequired = ["forge-token"]\n'
    '[surfaces]\ntransport = "direct"\n'
)


async def _project_in_build(resources: AppResources, repo: Path) -> UUID:
    project = await resources.projects.create("w", repo, max_cycles=3, config={})
    for expected, to in ((Phase.INTAKE, Phase.DESIGN), (Phase.DESIGN, Phase.BUILD)):
        await resources.projects.transition(project.project_id, expected=expected, to=to)
    await resources.design_specs.save(
        project.project_id,
        1,
        DesignSpec(
            objective="greet",
            constraints=(),
            non_goals=(),
            criteria=(),
            nfrs=(),
            walking_skeleton="hello",
        ),
    )
    return project.project_id


async def _preflight(resources: AppResources, project_id: UUID) -> StartupPreflightReport:
    return await resources.conductor_preflight.run(project_id=project_id, adapters={})


async def test_the_information_probe_is_wired_into_the_startup_preflight(tmp_path: Path) -> None:
    async with InMemoryApp(config=_CONFIG).open_app() as resources:
        project_id = await _project_in_build(resources, tmp_path)
        missing = await _preflight(resources, project_id)
        await resources.secrets.set_secret("forge-token", "t")
        present = await _preflight(resources, project_id)
    assert missing.feasibility.required_measured == 3
    assert present.feasibility.required_measured == 3


async def test_the_handlers_and_the_probe_share_one_spec_repository(tmp_path: Path) -> None:
    async with InMemoryApp(config=_CONFIG).open_app() as resources:
        await _project_in_build(resources, tmp_path)
    assert (tmp_path / ".vibey" / "runs" / "1" / "design" / "spec.json").is_file()
