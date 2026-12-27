# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The status, engines, cost, ledger, watch, deploy and first work commands, run against the
in-memory app (#427): no service, and every outside collaborator a fake."""

import asyncio
import json
from pathlib import Path
from uuid import UUID, uuid4

from tests.application.test_deploy_execute_handler import _sample_spec
from tests.cli import ops_support as ops
from tests.fakes.app import InMemoryApp
from tests.fakes.cli import RecordingTuiApp
from vibey.infrastructure.engine.repositories.file_deployment_state_repository import (
    FileDeploymentStateRepository,
)

memory_app = ops.memory_app


def test_status_command_text_and_json(memory_app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(ops.seed_status_project(memory_app, tmp_path))

    # Test text output
    res_text = ops.invoke(memory_app, ["status", str(project_id)])
    assert res_text.exit_code == 0, res_text.output
    assert "ops-status-proj" in res_text.stdout
    assert "INTAKE" in res_text.stdout
    assert "claudeloop" in res_text.stdout

    # Test JSON output
    res_json = ops.invoke(memory_app, ["status", "--json", str(project_id)])
    assert res_json.exit_code == 0, res_json.output
    payload = json.loads(res_json.stdout)
    assert payload["name"] == "ops-status-proj"
    assert payload["phase"] == "intake"
    assert payload["cycle"] == 1
    # The project's own integration branch, named by the domain: the delivery bridge
    # publishes exactly this, never a cycle-keyed name another project shares.
    assert payload["integration_branch"] == f"vibey/{project_id.hex[:8]}/1/integration"
    assert payload["queue_depth"]["ready"] == 1
    assert len(payload["circuits"]) == 1
    assert payload["circuits"][0]["engine_id"] == "claudeloop"


def test_engines_command(memory_app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(ops.seed_engines_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["engines", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "claudeloop" in res.stdout
    assert "closed" in res.stdout
    assert "$2.00" in res.stdout


def test_cost_command_shows_the_enforced_caps_and_the_ledger_spend(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    """The bug this guards (#210): `vibey cost` printed caps from a `budget`
    key nothing writes, so a project capped at $10 was shown "$40.00", and
    its spend came from engine_health, which is $0 in production."""
    project_id = asyncio.run(
        ops.seed_cost_project(
            memory_app, tmp_path, {"max_cycle_dollars": 10.0, "max_cycle_turns": 50}
        )
    )
    res = ops.invoke(memory_app, ["cost", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "Cycle spend:      $3.25 (2 turns)" in res.stdout
    assert "Cycle dollar cap: $10.00" in res.stdout
    assert "Cycle turn cap:   50" in res.stdout
    assert "Cap reached" not in res.stdout
    # Nothing enforces a lifetime cap, so none is printed.
    assert "Total Budget" not in res.stdout
    # The per-engine count is rotation selections, never labelled turns.
    assert "claudeloop: $0.00 (4 selections)" in res.stdout
    # The per-engine figure is metered BUILD spend that nothing resets (#209),
    # so it must not be labelled as this cycle's.
    assert "Per-engine (BUILD sessions, all cycles):" in res.stdout
    assert "current cycle" not in res.stdout


def test_cost_command_uncapped_ignores_the_legacy_budget_table(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    project_id = asyncio.run(
        ops.seed_cost_project(
            memory_app,
            tmp_path,
            {"budget": {"max_dollars_per_cycle": 40.0, "max_dollars_total": 250.0}},
        )
    )
    res = ops.invoke(memory_app, ["cost", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "Cycle dollar cap: none (uncapped)" in res.stdout
    assert "Cycle turn cap:   none" in res.stdout
    assert "$40.00" not in res.stdout
    assert "$250.00" not in res.stdout


def test_cost_command_says_when_the_cap_has_tripped(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    project_id = asyncio.run(ops.seed_cost_project(memory_app, tmp_path, {"max_cycle_dollars": 3}))
    res = ops.invoke(memory_app, ["cost", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "Cycle dollar cap: $3.00" in res.stdout
    assert "Cap reached: the next BUILD session parks a budget_exhausted gate." in res.stdout


def test_ledger_show_command(memory_app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(ops.seed_ledger_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["ledger", "show", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "QuestionAsked" in res.stdout
    assert "AnswerGiven" in res.stdout
    assert "#1" in res.stdout
    assert "#2" in res.stdout


def test_watch_command_with_no_projects(memory_app: InMemoryApp) -> None:
    """Watch command exits gracefully when no projects exist."""
    screen = RecordingTuiApp()

    res = ops.invoke(memory_app, ["watch"], on_a_terminal=lambda: True, dashboard_app=screen)

    assert res.exit_code == 1, res.output
    assert "no projects found" in res.output
    assert screen.kwargs == []


def test_watch_command_with_unknown_project_id(memory_app: InMemoryApp) -> None:
    """Watch command exits gracefully for unknown project ID."""
    screen = RecordingTuiApp()

    res = ops.invoke(
        memory_app, ["watch", str(uuid4())], on_a_terminal=lambda: True, dashboard_app=screen
    )

    assert res.exit_code == 1, res.output
    assert "unknown project" in res.output
    assert screen.kwargs == []


def test_status_uses_latest_project_when_no_id_given(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    asyncio.run(ops.seed_status_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["status"])
    assert res.exit_code == 0, res.output
    assert "ops-status-proj" in res.stdout


def test_status_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["status"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_engines_uses_latest_project_when_no_id_given(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    asyncio.run(ops.seed_engines_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["engines"])
    assert res.exit_code == 0, res.output
    assert "claudeloop" in res.stdout


def test_engines_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["engines"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_engines_with_no_engines_recorded(memory_app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with memory_app.open_app() as resources:
            p = await resources.projects.create("empty-eng", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = ops.invoke(memory_app, ["engines", str(pid)])
    assert res.exit_code == 0, res.output
    assert "no engines recorded" in res.output


def test_cost_uses_latest_project_when_no_id_given(memory_app: InMemoryApp, tmp_path: Path) -> None:
    asyncio.run(ops.seed_cost_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["cost"])
    assert res.exit_code == 0, res.output
    assert "ops-cost-proj" in res.stdout
    assert "Cycle dollar cap: none (uncapped)" in res.stdout


def test_cost_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["cost"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_cost_unknown_project_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["cost", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_ledger_no_subcommand_shows_help(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["ledger"])
    assert res.exit_code == 0
    assert "show" in res.output.lower()


def test_ledger_show_uses_latest_project_when_no_id_given(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    asyncio.run(ops.seed_ledger_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["ledger", "show"])
    assert res.exit_code == 0, res.output
    assert "QuestionAsked" in res.stdout


def test_ledger_show_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["ledger", "show"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_ledger_show_with_phase_filter(memory_app: InMemoryApp, tmp_path: Path) -> None:
    pid = asyncio.run(ops.seed_ledger_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["ledger", "show", str(pid), "--phase", "intake"])
    assert res.exit_code == 0, res.output
    assert "INTAKE" in res.stdout


def test_ledger_show_with_kind_filter(memory_app: InMemoryApp, tmp_path: Path) -> None:
    pid = asyncio.run(ops.seed_ledger_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["ledger", "show", str(pid), "--kind", "QuestionAsked"])
    assert res.exit_code == 0, res.output
    assert "QuestionAsked" in res.stdout
    assert "AnswerGiven" not in res.stdout
    by_name = ops.invoke(memory_app, ["ledger", "show", str(pid), "--kind", "answer_given"])
    assert "AnswerGiven" in by_name.stdout
    assert "QuestionAsked" not in by_name.stdout
    assert by_name.stderr == ""


def test_ledger_show_reads_a_kind_this_vibey_does_not_know(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    """vibey#275: one row a newer vibey wrote used to crash `ledger show`."""
    pid = asyncio.run(ops.seed_ledger_project_with_a_newer_kind(memory_app, tmp_path))

    res = ops.invoke(memory_app, ["ledger", "show", str(pid)])
    assert res.exit_code == 0, res.output
    assert "[INTAKE] FutureKindX" in res.stdout

    only = ops.invoke(memory_app, ["ledger", "show", str(pid), "--kind", "FutureKindX"])
    assert only.exit_code == 0, only.output
    assert "#3" in only.stdout
    assert "QuestionAsked" not in only.stdout
    assert "'FutureKindX' is not an event kind this vibey knows" in only.stderr


def test_ledger_show_refuses_an_empty_kind_before_connecting(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["ledger", "show", "--kind", " "])
    assert res.exit_code == 2
    assert "unknown event kind" in res.output


def test_status_with_no_engines_shows_no_engines_message(
    memory_app: InMemoryApp, tmp_path: Path
) -> None:
    async def seed() -> UUID:
        async with memory_app.open_app() as resources:
            p = await resources.projects.create("no-eng-proj", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = ops.invoke(memory_app, ["status", str(pid)])
    assert res.exit_code == 0, res.output
    assert "no engines recorded" in res.output


def test_deploy_status_uses_latest_project(memory_app: InMemoryApp, tmp_path: Path) -> None:
    asyncio.run(ops.seed_deploy_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["deploy", "status"])
    assert res.exit_code == 0, res.output
    assert "deploy-cli-proj" in res.stdout


def test_deploy_status_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "status"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_status_unknown_project(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "status", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_deploy_inspect_uses_latest_project(memory_app: InMemoryApp, tmp_path: Path) -> None:
    asyncio.run(ops.seed_deploy_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["deploy", "inspect"])
    assert res.exit_code == 0, res.output
    assert "spec_id" in res.output


def test_deploy_inspect_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "inspect"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_inspect_unknown_project(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "inspect", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_deploy_plan_uses_latest_project(memory_app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(ops.seed_deploy_project(memory_app, tmp_path))
    asyncio.run(FileDeploymentStateRepository(tmp_path).save_spec(project_id, _sample_spec()))
    res = ops.invoke(memory_app, ["deploy", "plan"])
    assert res.exit_code == 0, res.output
    assert "Plan Evaluation" in res.output


def test_deploy_plan_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "plan"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_plan_unknown_project(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "plan", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_deploy_cancel_uses_latest_project(memory_app: InMemoryApp, tmp_path: Path) -> None:
    asyncio.run(ops.seed_deploy_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["deploy", "cancel"])
    assert res.exit_code == 0, res.output
    assert "cancel requested" in res.output


def test_deploy_cancel_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "cancel"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_cancel_unknown_project(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "cancel", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_deploy_rollback_uses_latest_project(memory_app: InMemoryApp, tmp_path: Path) -> None:
    asyncio.run(ops.seed_deploy_project(memory_app, tmp_path))
    res = ops.invoke(memory_app, ["deploy", "rollback"])
    assert res.exit_code == 3, res.output
    assert "deploy_review" in res.output


def test_deploy_rollback_no_projects_exits_with_error(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "rollback"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_rollback_unknown_project(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["deploy", "rollback", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_work_once_unknown_project(memory_app: InMemoryApp) -> None:
    res = ops.invoke(memory_app, ["work", str(uuid4())])
    assert res.exit_code != 0
