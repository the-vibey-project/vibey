# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey new`, `answer`, `design accept`, `visual`, `gates`, `worker` and `deploy` over
the in-memory app, with no server (#443)."""

import asyncio
import json
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner

from tests.cli.ops_support import invoke
from tests.cli.test_ops_worker_loop import (
    _ComposedWithFakeWakeup,
    _FailingHousekeeping,
    _interrupted,
)
from tests.fakes.app import InMemoryApp
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.phase import Phase

SPEC = {
    "objective": "a section",
    "walking_skeleton": "one post end to end",
    "criteria": [
        {"criterion_id": "C1", "given": "a post", "when": "built", "then": "ok", "fit": "a test"}
    ],
}


def _spec(tmp_path: Path) -> Path:
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(SPEC))
    return path


def _ok(app: InMemoryApp, *args: str) -> str:
    result = invoke(app, list(args))
    assert result.exit_code == 0, result.output
    return result.stdout


def _new(app: InMemoryApp, repo: Path, *args: str) -> str:
    return _ok(app, "new", "w", "--repo", str(repo), "--ignore-sabbath", *args)


def _id(output: str) -> str:
    return output.splitlines()[0].removeprefix("project ")


@pytest.mark.parametrize(
    "args",
    [
        ["--skills-context-mode", "loud"],
        ["--design-default-scope", "widest"],
    ],
)
def test_new_refuses_an_option_it_does_not_know(args: list[str], tmp_path: Path) -> None:
    result = invoke(InMemoryApp(), ["new", "w", "--repo", str(tmp_path), "--ignore-sabbath", *args])

    assert result.exit_code == 2, result.output


def test_new_refuses_a_forbidden_project_file(tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text("[engine_environment]\nPATH = '/tmp'\n")

    result = invoke(InMemoryApp(), ["new", "w", "--repo", str(tmp_path), "--ignore-sabbath"])

    assert result.exit_code == 2 and "vibey.toml:" in result.output


def test_new_keeps_the_caps_skills_scope_and_intake_it_is_given(tmp_path: Path) -> None:
    app = InMemoryApp()

    out = _new(
        app,
        tmp_path,
        "--max-cycle-dollars",
        "3",
        "--max-cycle-turns",
        "7",
        "--skills-context-mode",
        "shadow",
        "--design-default-scope",
        "model",
        "--intake",
        "please build it",
        "--json",
    )

    async def config() -> dict[str, object]:
        async with app.open_app() as resources:
            project = await resources.projects.get(UUID(json.loads(out)["project_id"]))
            assert project is not None
            return dict(project.config)

    kept = asyncio.run(config())
    assert (kept["max_cycle_dollars"], kept["max_cycle_turns"]) == (3.0, 7)
    assert kept["skills_context"] == {"mode": "shadow", "budget": 6000}
    assert kept["design"] == {"interview": {"default_scope": "model"}}


def test_new_with_a_reviewed_spec_enters_build(tmp_path: Path) -> None:
    out = _new(InMemoryApp(), tmp_path, "--accept-spec-json", str(_spec(tmp_path)))

    assert "design skipped; entered build" in out


@pytest.mark.parametrize("visual", [False, True])
def test_a_design_is_accepted_with_or_without_the_visual_stage(
    visual: bool, tmp_path: Path
) -> None:
    app = InMemoryApp()
    pid = _id(_new(app, tmp_path))
    flag = "--visual" if visual else "--no-visual"

    async def settle_the_interview() -> None:
        async with app.open_app() as resources:
            job = await resources.jobs.claim(UUID(pid), owner="w", lease=timedelta(seconds=30))
            assert job is not None and await resources.jobs.ack(job.id, owner="w")

    asyncio.run(settle_the_interview())

    out = _ok(app, "design", "accept", pid, "--spec-json", str(_spec(tmp_path)), flag)

    assert f"accepted design for {pid}; entered " in out
    assert "visual" in _ok(app, "visual")


@pytest.mark.parametrize("verb", ["accept", "waive"])
def test_the_visual_stage_is_not_settled_without_its_inventory(verb: str, tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _id(_new(app, tmp_path))

    result = invoke(app, ["visual", verb, pid])

    assert result.exit_code != 0


def test_an_unknown_project_cannot_be_accepted(tmp_path: Path) -> None:
    result = invoke(InMemoryApp(), ["design", "accept", str(uuid4())])

    assert result.exit_code != 0 and "unknown project" in result.output


def _gate(app: InMemoryApp, project_id: str) -> str:
    async def raise_gate() -> UUID:
        async with app.open_app() as resources:
            request = HumanGateRequest(kind="question", prompt="which?")
            record = await resources.gates.raise_gate(UUID(project_id), None, request)
            return record.gate_id

    return str(asyncio.run(raise_gate()))


@pytest.mark.parametrize(
    "args",
    [
        ["q-1=a", "--defaults", "--choice", "x"],
        [],
        ["--raw", "{"],
        ["--raw", "[]"],
    ],
)
def test_an_answer_that_cannot_be_sent_is_a_usage_error(args: list[str]) -> None:
    result = invoke(InMemoryApp(), ["answer", str(uuid4()), *args])

    assert result.exit_code == 2, result.output


@pytest.mark.parametrize(
    "args",
    [["--choice", "a"], ["--verdict", "ok"], ["--raw", "{}"], ["q-1=a"], ["--defaults"]],
)
def test_every_form_of_answer_is_recorded_once(args: list[str], tmp_path: Path) -> None:
    app = InMemoryApp()
    gate = _gate(app, _id(_new(app, tmp_path)))
    request = ["answer", gate, *args, "--request-id", "r1"]

    assert f"answered {gate} as " in _ok(app, *request)
    assert "nothing changed" in _ok(app, *request)


def test_projects_and_gates_are_listed_and_reminded(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _id(_new(app, tmp_path))
    gate = _gate(app, pid)

    assert pid in _ok(app, "projects")
    assert gate in _ok(app, "gates")
    assert invoke(app, ["gates", "--dry-run"]).exit_code == 2
    _ok(app, "gates", "--remind", "--dry-run")
    _ok(app, "gates", "--remind")


@pytest.mark.parametrize("verb", ["plan", "cancel", "rollback"])
def test_a_deploy_subcommand_needs_a_known_project(verb: str) -> None:
    app = InMemoryApp()
    assert "deploy" in _ok(app, "deploy")

    result = invoke(app, ["deploy", verb, str(uuid4())])

    assert result.exit_code == 1 and "unknown project" in result.output


@pytest.mark.parametrize("verb", ["plan", "cancel", "rollback"])
def test_a_deploy_subcommand_resolves_a_named_project_and_checks_its_phase(
    verb: str, tmp_path: Path
) -> None:
    app = InMemoryApp()
    pid = _id(_new(app, tmp_path))

    result = invoke(app, ["deploy", verb, pid])

    assert result.exit_code == 3, result.output
    assert f"deploy {verb} applies in" in result.output
    assert "the project is in design" in result.output


def test_design_alone_prints_its_help() -> None:
    assert "resume" in _ok(InMemoryApp(), "design")


def test_watch_off_a_terminal_prints_one_snapshot_and_refuses_a_replay(tmp_path: Path) -> None:
    app = InMemoryApp()
    pid = _id(_new(app, tmp_path))

    assert "one snapshot" in invoke(app, ["watch", pid]).stderr
    assert invoke(app, ["watch", pid, "--replay"]).exit_code == 2


def _queued(app: InMemoryApp, repo: Path, config: dict[str, object] | None = None) -> None:
    async def seed() -> None:
        async with app.open_app() as resources:
            project = await resources.projects.create(
                "served", repo, max_cycles=1, config=config or {}
            )
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key="one",
                )
            )

    asyncio.run(seed())


def _work(wired: _ComposedWithFakeWakeup, *args: str, code: int = 0) -> str:
    result = CliRunner().invoke(Main.app, ["worker", *args], obj=wired.composition)
    assert result.exit_code == code, result.output
    return result.output


@pytest.mark.parametrize("flag", [["--project", str(uuid4())], ["--wait-for-project", "1"]])
def test_all_projects_takes_no_single_project_flag(flag: list[str]) -> None:
    result = invoke(InMemoryApp(), ["worker", "--all-projects", *flag])

    assert result.exit_code == 2


def test_all_projects_serves_whichever_project_holds_the_next_job(tmp_path: Path) -> None:
    app = InMemoryApp()
    _queued(app, tmp_path)

    out = _work(_ComposedWithFakeWakeup(app), "--all-projects", "--once")

    assert "serving project=served" in out and "processed one job" in out


@pytest.mark.parametrize(
    ("config", "args", "reason"),
    [
        ({"engine_environment": 3}, [], "project served refused (engine_environment"),
        ({}, ["--engines", "qwenloop"], "project served refused: its jobs stay queued"),
    ],
)
def test_all_projects_leaves_a_project_it_cannot_serve_queued(
    config: dict[str, object],
    args: list[str],
    reason: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # An operator's shell may have switched the engine on; then the worker rightly serves it.
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    app = InMemoryApp()
    _queued(app, tmp_path, config)

    out = _work(_ComposedWithFakeWakeup(app), "--all-projects", "--once", *args)

    assert reason in out and "no ready job" in out


@pytest.mark.parametrize("jobs", [False, True])
def test_all_projects_reports_failing_housekeeping_and_waits(jobs: bool, tmp_path: Path) -> None:
    app = InMemoryApp()
    if jobs:
        _queued(app, tmp_path)

    out = _work(_FailingHousekeeping(app, _interrupted), "--all-projects", code=130)

    assert "gate reminders failed: the ledger went away" in out
    assert ("queue reap failed" in out) is jobs


def test_migrate_refuses_without_the_owners_address() -> None:
    result = CliRunner().invoke(Main.app, ["migrate"], env={"VIBEY_PG_MIGRATE_URL": ""})

    assert result.exit_code == 2 and "VIBEY_PG_MIGRATE_URL is not set" in result.output
