# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey config refresh`, end to end against real PostgreSQL as the application role."""

import asyncio
import json
import os
from pathlib import Path
from uuid import UUID

import asyncpg
import pytest
from typer.testing import CliRunner

from tests.db_roles import TestDatabaseRoles
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.config_command import ConfigCommand
from vibey.domain.engine.models.config_refresh_refused import ConfigRefreshRefused
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.infrastructure.engine.models.process_info import ProcessInfo
from vibey.infrastructure.engine.models.stop_plan import StopPlan

pytestmark = pytest.mark.integration
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
ROLES = TestDatabaseRoles.from_environ(os.environ)
TOML = """[gates]
test_command = "uv run pytest"
working_directory = "backend"
"""
SPEC = {
    "objective": "greet",
    "constraints": [],
    "non_goals": [],
    "criteria": [{"criterion_id": "AC-1", "given": "g", "when": "w", "then": "t", "fit": "f"}],
    "nfrs": [],
    "walking_skeleton": "one path",
}


class Workers:
    def __init__(self, *pids: int) -> None:
        self.pids = pids

    def plan(self, project_id: str | None = None, *, include_shared: bool = False) -> StopPlan:
        return StopPlan(
            workers=tuple(
                ProcessInfo(pid=pid, ppid=1, uid=1, state="S", argv=("vibey", "worker"))
                for pid in self.pids
            ),
            descendants=(),
        )


def _owner() -> str:
    return os.environ["VIBEY_TEST_DATABASE_URL"]


@pytest.fixture(autouse=True)
def _a_fresh_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fresh() -> None:
        conn = await asyncpg.connect(_owner())
        try:
            await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
            await conn.execute("CREATE SCHEMA public")
        finally:
            await conn.close()
        await ROLES.restore(_owner(), BootstrapSupport.migrations_dir())

    asyncio.run(fresh())
    monkeypatch.setenv("VIBEY_PG_URL", ROLES.app_dsn(_owner()))


async def _sql(sql: str, *args: object) -> list[asyncpg.Record]:
    conn = await asyncpg.connect(_owner())
    try:
        return list(await conn.fetch(sql, *args))
    finally:
        await conn.close()


async def _create(repo: Path, *, spec: bool = True) -> UUID:
    """A project mid-BUILD whose one queued item was planned with bare pytest."""
    (repo / "vibey.toml").write_text(TOML)
    if spec:
        path = repo / ".vibey/runs/1/design/spec.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(SPEC))
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "greeter", repo, max_cycles=3, config={"max_cycle_dollars": 5.0}
        )
        job = await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=1,
                phase=Phase.BUILD,
                kind="build.verify",
                idempotency_key="v",
                work_item_id="ws",
                payload={"verification": {"commands": ["pytest backend/tests/x.py"]}},
            )
        )
        await resources.gates.raise_gate(
            project.project_id, job.id, HumanGateRequest(kind="defect", prompt="?")
        )
    await _sql("UPDATE project SET phase = 'build' WHERE id = $1", project.project_id)
    return project.project_id


def _run(*args: object) -> tuple[int, str]:
    """Through the real command line. Not for `--yes`: that looks for running workers on
    this machine, so those runs go through `_apply`, which is handed its own census."""
    result = runner.invoke(Main.app, ["config", "refresh", *map(str, args)])
    return result.exit_code, result.output


def _apply(
    pid: UUID,
    *,
    tables: tuple[str, ...] = (),
    replan: bool = False,
    reason: str = "",
    workers: Workers | None = None,
    as_json: bool = False,
) -> None:
    command = ConfigCommand(workers=workers or Workers())
    asyncio.run(
        command.refresh(
            pid,
            tables=tables,
            replan=replan,
            reason=reason,
            by=None,
            yes=True,
            as_json=as_json,
        )
    )


def _stored(pid: UUID) -> tuple[dict[str, object], int]:
    (row,) = asyncio.run(_sql("SELECT config, cycle FROM project WHERE id = $1", pid))
    return json.loads(row["config"]), row["cycle"]


def test_without_yes_it_only_shows_what_would_change_and_why_not(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path))

    code, out = _run(pid)

    assert code == 0, out
    assert "test_command" in out and "--replan" in out and "nothing written" in out
    assert _stored(pid) == ({"max_cycle_dollars": 5.0}, 1)


def test_queued_commands_that_would_break_refuse_it(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path))

    with pytest.raises(ConfigRefreshRefused, match="'ws'"):
        _apply(pid)

    assert _stored(pid) == ({"max_cycle_dollars": 5.0}, 1)


def test_replan_applies_and_plans_the_next_cycle(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pid = asyncio.run(_create(tmp_path))
    code, preview = _run(pid, "--replan")
    assert code == 0 and "plans BUILD again as cycle 2" in preview, preview
    assert "$0.00" in preview and "$5.00" in preview and "nothing written" in preview

    _apply(pid, replan=True, reason="gates could not start")

    assert "planned again as cycle 2" in capsys.readouterr().out
    config, cycle = _stored(pid)
    assert cycle == 2 and config["max_cycle_dollars"] == 5.0
    assert config["gates"] == {"test_command": "uv run pytest", "working_directory": "backend"}
    jobs = asyncio.run(_sql("SELECT kind, state::text, cycle FROM job ORDER BY cycle, kind"))
    assert [tuple(row) for row in jobs] == [
        ("build.verify", "cancelled", 1),
        ("build.decompose", "ready", 2),
    ]
    assert asyncio.run(_sql("SELECT 1 FROM human_gate WHERE answered_at IS NULL")) == []
    assert (tmp_path / ".vibey/runs/2/design/spec.json").is_file()
    (event,) = asyncio.run(_sql("SELECT payload FROM event WHERE kind = 'ProjectConfigRefreshed'"))
    payload = json.loads(event["payload"])
    assert payload["tables"] == {"gates": ["test_command", "working_directory"]}
    assert payload["reason"] == "gates could not start" and payload["replanned"] is True
    assert "uv run pytest" not in event["payload"]


def test_a_refresh_with_no_queued_conflict_only_writes_settings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pid = asyncio.run(_create(tmp_path))
    asyncio.run(_sql("UPDATE job SET state = 'succeeded'"))

    _apply(pid, as_json=True)

    report = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert report["written"] and not report["replanned"] and report["cycle"] == 1
    _apply(pid)
    assert "nothing to change" in capsys.readouterr().out


def test_a_key_taken_out_of_the_file_is_shown_as_removed(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path))
    asyncio.run(
        _sql(
            """UPDATE project SET config = '{"gates": {"timeout_seconds": 9}}' WHERE id = $1""", pid
        )
    )

    code, out = _run(pid)

    assert code == 0 and "timeout_seconds = (removed)" in out, out


def test_bad_requests_are_refused(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path))

    with pytest.raises(ConfigRefreshRefused, match="--reason"):
        _apply(pid, replan=True)
    code, out = _run(pid, "--table", "publish")

    assert code != 0 and "publish" in out, out


def test_no_spec_no_replan_and_no_file_no_refresh(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path, spec=False))

    with pytest.raises(ConfigRefreshRefused, match="spec"):
        _apply(pid, replan=True, reason="r")
    (tmp_path / "vibey.toml").unlink()
    with pytest.raises(ConfigRefreshRefused, match="vibey.toml"):
        _apply(pid)


def test_a_running_worker_refuses_it(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path))

    with pytest.raises(ConfigRefreshRefused, match="pid 42"):
        _apply(pid, replan=True, reason="r", workers=Workers(42))

    assert _stored(pid)[1] == 1


def test_an_unknown_project_is_said_plainly() -> None:
    code, out = _run("00000000-0000-0000-0000-000000000000")

    assert code == 1 and "unknown project" in out


def test_a_changed_table_that_was_not_asked_for_is_named(tmp_path: Path) -> None:
    """It said "nothing to change" while a new `[build] review_plan` sat in the file."""
    pid = asyncio.run(_create(tmp_path))
    (tmp_path / "vibey.toml").write_text(TOML + "\n[build]\nreview_plan = true\n")

    code, out = _run(pid)

    assert code == 0, out
    assert "[build] also differs" in out and "--table build" in out
    code, out = _run(pid, "--json")
    assert json.loads(out.strip().splitlines()[-1])["not_refreshed"] == {"build": ["review_plan"]}


async def _direct_job(pid: UUID, *checks: str) -> None:
    """The finished decompose job of a `vibey new --build`, which carries its request."""
    async with BootstrapSupport.build_app() as resources:
        await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=pid,
                cycle=1,
                phase=Phase.BUILD,
                kind="build.decompose",
                idempotency_key="direct-entry",
                payload={"direct": {"checks": list(checks), "items": [], "findings": []}},
            )
        )
    await _sql("UPDATE job SET state = 'succeeded' WHERE idempotency_key = 'direct-entry'")


def test_replanning_a_direct_build_stays_a_direct_build(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path))
    asyncio.run(_direct_job(pid, "uv run pytest tests/x.py"))

    _apply(pid, replan=True, reason="gates could not start")

    (row,) = asyncio.run(
        _sql("SELECT payload FROM job WHERE kind = 'build.decompose' AND cycle = 2")
    )
    assert json.loads(row["payload"])["direct"]["checks"] == ["uv run pytest tests/x.py"]


def test_the_persons_own_check_must_fit_the_new_settings(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path))
    asyncio.run(_direct_job(pid, "pytest backend/tests/x.py"))

    with pytest.raises(ConfigRefreshRefused, match="your own check"):
        _apply(pid, replan=True, reason="r")

    assert _stored(pid)[1] == 1


def test_replanning_a_planned_build_carries_no_direct_request(tmp_path: Path) -> None:
    pid = asyncio.run(_create(tmp_path))

    async def planned() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=pid,
                    cycle=1,
                    phase=Phase.BUILD,
                    kind="build.decompose",
                    idempotency_key="planned-entry",
                )
            )
        await _sql("UPDATE job SET state = 'succeeded' WHERE idempotency_key = 'planned-entry'")

    asyncio.run(planned())

    _apply(pid, replan=True, reason="gates could not start")

    (row,) = asyncio.run(
        _sql("SELECT payload FROM job WHERE kind = 'build.decompose' AND cycle = 2")
    )
    assert "direct" not in json.loads(row["payload"])


async def _ask_about_deploying(pid: UUID) -> UUID:
    async with BootstrapSupport.build_app() as resources:
        job = await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=pid,
                cycle=1,
                phase=Phase.REVIEW,
                kind="review.deployment_choice",
                idempotency_key="choice",
            )
        )
        gate = await resources.gates.raise_gate(
            pid,
            job.id,
            HumanGateRequest(
                kind="choice",
                prompt=HubScopeSupport.DEPLOYMENT_OPT_IN_PROMPT,
                options=HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS,
            ),
        )
    return gate.gate_id


def test_deploy_copies_only_skip_and_says_what_it_left(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pid = asyncio.run(_create(tmp_path))
    (tmp_path / "vibey.toml").write_text('[deploy]\ntarget = "azure"\nskip = true\n')

    _apply(pid, tables=("deploy",))

    out = capsys.readouterr().out
    assert "[deploy]\n  skip = true" in out
    assert "deploy.target stays as stored: a refresh does not change it" in out
    assert "already open" not in out
    assert _stored(pid)[0] == {"max_cycle_dollars": 5.0, "deploy": {"skip": True}}


def test_an_open_deployment_question_is_left_for_the_person(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pid = asyncio.run(_create(tmp_path))
    gate_id = asyncio.run(_ask_about_deploying(pid))
    (tmp_path / "vibey.toml").write_text("[deploy]\nskip = true\n")

    _apply(pid, tables=("deploy",))

    out = capsys.readouterr().out
    assert f"vibey answer {gate_id} --choice local_only" in out
    assert (
        asyncio.run(_sql("SELECT answered_at FROM human_gate WHERE gate_id = $1", gate_id))[0][
            "answered_at"
        ]
        is None
    )

    _apply(pid, tables=("deploy",), as_json=True)

    assert json.loads(capsys.readouterr().out)["deployment_gate"] == str(gate_id)
