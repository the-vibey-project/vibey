# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey new --build` and `--plan`: a project that starts in BUILD."""

import asyncio
import json
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest

from tests.cli.ops_support import invoke
from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.job_record import JobRecord

ITEM = {
    "item_id": "one",
    "title": "do one",
    "verification": {"commands": ["make test"]},
}


def _new(app: InMemoryApp, repo: Path, *args: str):  # type: ignore[no-untyped-def]
    return invoke(app, ["new", "w", "--repo", str(repo), "--ignore-sabbath", *args])


def _file(tmp_path: Path, name: str, text: str) -> str:
    path = tmp_path / name
    path.write_text(text)
    return str(path)


def _plan(tmp_path: Path, *items: dict[str, object], **more: object) -> str:
    return _file(tmp_path, "plan.json", json.dumps({"items": list(items), **more}))


def _entry(app: InMemoryApp, output: str) -> JobRecord:
    project_id = UUID(output.splitlines()[0].removeprefix("project "))

    async def claim() -> JobRecord:
        async with app.open_app() as resources:
            job = await resources.jobs.claim(project_id, owner="w", lease=timedelta(seconds=30))
            assert job is not None
            return job

    return asyncio.run(claim())


def test_a_task_goes_straight_to_build(tmp_path: Path) -> None:
    app = InMemoryApp()
    (tmp_path / "go.mod").write_text("module x\n")

    result = _new(app, tmp_path, "--intake", "Add a flag", "--build")

    assert result.exit_code == 0, result.output
    assert "design skipped; entered build" in result.stdout
    assert "check: " in result.stdout and "vibey worker --project" in result.stdout
    job = _entry(app, result.stdout)
    assert job.kind == "build.decompose"
    assert job.payload["direct"] == {"checks": [], "items": [], "findings": []}


def test_a_task_from_a_file_keeps_its_own_check(tmp_path: Path) -> None:
    app = InMemoryApp()
    task = _file(tmp_path, "spec.md", "# Add a flag\n\nDetails.\n")

    result = _new(app, tmp_path, "--intake-file", task, "--build", "--check", "make check")

    assert result.exit_code == 0, result.output
    assert "check: make check" in result.stdout
    assert _entry(app, result.stdout).payload["direct"]["checks"] == ["make check"]


def test_a_task_file_without_build_only_seeds_design(tmp_path: Path) -> None:
    task = _file(tmp_path, "spec.md", "Add a flag")

    result = _new(InMemoryApp(), tmp_path, "--intake-file", task)

    assert result.exit_code == 0 and "design job" in result.stdout, result.output


def test_a_persons_plan_is_the_work(tmp_path: Path) -> None:
    app = InMemoryApp()

    result = _new(app, tmp_path, "--plan", _plan(tmp_path, ITEM, objective="ship"))

    assert result.exit_code == 0, result.output
    (item,) = _entry(app, result.stdout).payload["direct"]["items"]
    assert item["item_id"] == "one"
    assert item["verification"]["criteria_checked"] == ["AC-1"]


def test_a_reviewed_spec_can_be_built_as_one_item(tmp_path: Path) -> None:
    app = InMemoryApp()
    spec = _file(
        tmp_path,
        "spec.json",
        json.dumps(
            {
                "objective": "a section",
                "walking_skeleton": "one post",
                "criteria": [
                    {"criterion_id": "C1", "given": "g", "when": "w", "then": "t", "fit": "f"}
                ],
            }
        ),
    )

    result = _new(app, tmp_path, "--accept-spec-json", spec, "--build")

    assert result.exit_code == 0, result.output
    assert _entry(app, result.stdout).payload["direct"]["items"] == []


def test_json_output_names_the_check(tmp_path: Path) -> None:
    result = _new(InMemoryApp(), tmp_path, "--intake", "x", "--build", "--check", "make", "--json")

    assert json.loads(result.stdout)["check"] == ["make"]


@pytest.mark.parametrize(
    ("args", "said"),
    [
        (["--build"], "--intake"),
        (["--intake", "a", "--intake-file", "b"], "--intake-file"),
        (["--intake", "a", "--check", "make"], "--check"),
        (["--intake", "x" * 12_001, "--build"], "12000"),
        (["--intake-file", "nowhere.md", "--build"], "nowhere.md"),
        (["--plan", "nowhere.json"], "nowhere.json"),
    ],
)
def test_contradictions_are_refused(args: list[str], said: str, tmp_path: Path) -> None:
    result = _new(InMemoryApp(), tmp_path, *args)

    assert result.exit_code == 2 and said in result.output, result.output
    assert "project " not in result.stdout


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("not json", "--plan"),
        ("[]", "items"),
        ('{"items": []}', "items"),
        (json.dumps({"items": [ITEM, ITEM]}), "duplicate"),
        (json.dumps({"items": [{**ITEM, "depends_on": ["ghost"]}]}), "ghost"),
        (json.dumps({"items": [{**ITEM, "verification": {}}]}), "verification command"),
        (json.dumps({"items": [ITEM], "criteria": [{"nope": 1}]}), "--plan"),
    ],
)
def test_a_bad_plan_leaves_no_project(text: str, said: str, tmp_path: Path) -> None:
    result = _new(InMemoryApp(), tmp_path, "--plan", _file(tmp_path, "plan.json", text))

    assert result.exit_code == 2 and said in result.output, result.output
    assert "project " not in result.stdout


def test_a_plan_that_cannot_have_a_check_or_a_spec(tmp_path: Path) -> None:
    plan = _plan(tmp_path, ITEM)

    for extra in (["--check", "make"], ["--accept-spec-json", "s.json"], ["--intake", "x"]):
        result = _new(InMemoryApp(), tmp_path, "--plan", plan, *extra)
        assert result.exit_code == 2 and "--plan" in result.output, result.output


def test_a_plan_is_judged_by_the_projects_own_test_runner(tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text('[gates]\ntest_command = "uv run pytest"\n')
    plan = _plan(tmp_path, {**ITEM, "verification": {"commands": ["pytest"]}})

    result = _new(InMemoryApp(), tmp_path, "--plan", plan)

    assert result.exit_code == 2 and "uv run pytest" in result.output, result.output


def test_a_plan_out_of_order_says_how_to_fix_it(tmp_path: Path) -> None:
    later = {**ITEM, "item_id": "two", "depends_on": ["one"]}

    result = _new(InMemoryApp(), tmp_path, "--plan", _plan(tmp_path, later, ITEM))

    assert result.exit_code == 2 and "after the ones it depends on" in result.output
    assert "model" not in result.output


def test_a_blank_check_is_refused(tmp_path: Path) -> None:
    result = _new(InMemoryApp(), tmp_path, "--intake", "x", "--build", "--check", "  ")

    assert result.exit_code == 2 and "--check needs a command" in result.output, result.output
