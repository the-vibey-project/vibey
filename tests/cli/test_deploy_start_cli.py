# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey deploy start`, and `vibey new --deploy` / `--review` for code that exists (ADR-0146)."""

import asyncio
import json
from pathlib import Path
from uuid import UUID

import pytest
from click.testing import Result

from tests.cli import ops_support as ops
from vibey.domain.engine.models.phase import Phase


def _new(app: ops.InMemoryApp, repo: Path, *args: str) -> Result:
    return ops.invoke(app, ["new", "site", "--repo", str(repo), "--ignore-sabbath", *args])


def _project(app: ops.InMemoryApp) -> tuple[Phase, list[str], dict[str, object]]:
    async def load() -> tuple[Phase, list[str], dict[str, object]]:
        async with app.open_app() as resources:
            project = await resources.projects.get_latest()
            assert project is not None and isinstance(project.phase, Phase)
            jobs = await resources.jobs.list_for_cycle(
                project.project_id, cycle=1, kind="deploy.design"
            )
            return project.phase, [job.kind for job in jobs], dict(project.config)

    return asyncio.run(load())


def test_new_deploy_goes_straight_to_the_deployment_interview(tmp_path: Path) -> None:
    app = ops.InMemoryApp()

    result = _new(app, tmp_path, "--deploy")

    assert result.exit_code == 0, result.output
    assert "design, build and review skipped; entered deploy" in result.output
    assert "next: vibey worker --project " in result.output
    assert "stock image" in result.output
    assert _project(app)[:2] == (Phase.DEPLOY, ["deploy.design"])


def test_new_deploy_keeps_the_declared_target_and_says_json(tmp_path: Path) -> None:
    app = ops.InMemoryApp()
    (tmp_path / "vibey.toml").write_text('[deploy]\ntarget = "azure"\nskip = true\n')

    result = _new(app, tmp_path, "--deploy", "--json")

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["outcome"].endswith("entered deploy")
    assert _project(app)[2]["deploy"] == {"target": "azure"}


@pytest.mark.parametrize(
    "extra",
    [
        ["--build"],
        ["--intake", "x"],
        ["--intake-file", "x.md"],
        ["--accept-spec-json", "x.json"],
        ["--plan", "x.json"],
        ["--check", "make"],
        ["--no-deploy"],
    ],
)
def test_new_deploy_refuses_what_it_would_ignore(tmp_path: Path, extra: list[str]) -> None:
    app = ops.InMemoryApp()

    result = _new(app, tmp_path, "--deploy", *extra)

    assert result.exit_code == 2
    assert "--deploy" in result.output


def test_deploy_start_sends_a_finished_project_to_deployment(tmp_path: Path) -> None:
    app = ops.InMemoryApp()

    async def finished() -> UUID:
        async with app.open_app() as resources:
            project = await resources.projects.create(
                "p", tmp_path, max_cycles=3, config={"deploy": {"skip": True}}
            )
            for expected, to in (
                (Phase.INTAKE, Phase.DESIGN),
                (Phase.DESIGN, Phase.BUILD),
                (Phase.BUILD, Phase.REVIEW),
                (Phase.REVIEW, Phase.DONE),
            ):
                await resources.projects.transition(project.project_id, expected=expected, to=to)
            return project.project_id

    pid = asyncio.run(finished())

    result = ops.invoke(app, ["deploy", "start", str(pid), "--by", "adam"])

    assert result.exit_code == 0, result.output
    assert f"next: vibey worker --project {pid}" in result.output
    assert _project(app) == (Phase.DEPLOY, ["deploy.design"], {})

    again = ops.invoke(app, ["deploy", "start", str(pid)])

    assert again.exit_code != 0
    assert "only for a new project or a finished one" in again.output


def _review_jobs(app: ops.InMemoryApp) -> tuple[Phase, list[dict[str, object]]]:
    async def load() -> tuple[Phase, list[dict[str, object]]]:
        async with app.open_app() as resources:
            project = await resources.projects.get_latest()
            assert project is not None and isinstance(project.phase, Phase)
            assert await resources.design_specs.load(project.project_id, 1) is not None
            jobs = await resources.jobs.list_for_cycle(
                project.project_id, cycle=1, kind="review.demo"
            )
            return project.phase, [dict(job.payload) for job in jobs]

    return asyncio.run(load())


def test_new_review_starts_existing_code_at_review(tmp_path: Path) -> None:
    app = ops.InMemoryApp()

    result = _new(app, tmp_path, "--review", "--intake", "A greeter", "--check", "true")

    assert result.exit_code == 0, result.output
    assert "design and build skipped; entered review" in result.output
    assert "next: vibey worker --project " in result.output
    assert _review_jobs(app) == (
        Phase.REVIEW,
        [{"existing_code": True, "run_commands": ["true"]}],
    )


@pytest.mark.parametrize("extra", [["--build"], ["--plan", "x.json"]])
def test_new_review_refuses_what_it_would_ignore(tmp_path: Path, extra: list[str]) -> None:
    app = ops.InMemoryApp()

    result = _new(app, tmp_path, "--review", "--intake", "x", *extra)

    assert result.exit_code == 2
    assert "--review" in result.output


def test_new_review_needs_to_be_told_what_the_code_is_for(tmp_path: Path) -> None:
    app = ops.InMemoryApp()

    result = _new(app, tmp_path, "--review", "--check", "true")

    assert result.exit_code == 2
    assert "--review needs to know what the code is for" in result.output
