# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey deploy status` names the project's deploy target, or says none was stored."""

import asyncio
from pathlib import Path
from uuid import UUID

from click.testing import Result

from tests.cli import ops_support as ops


def _status(tmp_path: Path, config: dict[str, object]) -> Result:
    app = ops.InMemoryApp()

    async def seed() -> UUID:
        async with app.open_app() as resources:
            project = await resources.projects.create("p", tmp_path, max_cycles=5, config=config)
            return project.project_id

    return ops.invoke(app, ["deploy", "status", str(asyncio.run(seed()))])


def test_the_stored_target_sits_between_cycle_and_endpoint(tmp_path: Path) -> None:
    output = _status(tmp_path, {"deploy": {"target": "azure"}}).output

    assert "Target:     azure\n" in output
    assert output.index("Cycle:") < output.index("Target:") < output.index("Endpoint:")


def test_a_paid_declaration_is_named_beside_the_cloud_it_reached(tmp_path: Path) -> None:
    result = _status(tmp_path, {"deploy": {"target": "paid"}})

    assert result.exit_code == 0, result.output
    assert (
        "Target:     azure (declared 'paid': Azure is the default paid cloud until the AWS "
        "adapter exists, sub-doctrine 8.b)\n"
    ) in result.output


def test_a_project_with_no_deploy_table_says_the_target_is_a_default(tmp_path: Path) -> None:
    result = _status(tmp_path, {"project": {"name": "p"}})

    assert result.exit_code == 0, result.output
    assert "Target:     openstack (default; this project stored no [deploy] table)" in result.output


def test_an_invalid_stored_target_is_refused_by_name(tmp_path: Path) -> None:
    result = _status(tmp_path, {"deploy": {"target": "gcp"}})

    assert result.exit_code == 3
    assert "deploy.target" in result.output


def test_a_table_that_only_skips_names_no_target(tmp_path: Path) -> None:
    result = _status(tmp_path, {"deploy": {"skip": True}})

    assert "Target:     openstack (default; this project stored no [deploy] table)" in result.output
