# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import asyncio
import dataclasses
import json
import os
import subprocess
import sys
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import asyncpg
import pytest
from click.testing import Result
from typer.testing import CliRunner

from tests.db_roles import TestDatabaseRoles
from tests.fakes.cloud_cli import ScriptedCloudCli
from tests.fakes.queue import InMemoryJobReadyNotifier, InMemoryJobWakeupOpener
from tests.support.scratch_schema import ScratchSchema
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.feasibility_assessment import FeasibilityAssessment
from vibey.application.engine.contracts.startup_preflight_report import StartupPreflightReport
from vibey.application.engine.services.interfaces.engine_adapter_interface import (
    EngineAdapterInterface,
)
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.models.command_result import CommandResult
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus
from vibey.infrastructure.engine.services.az_cli_client_adapter import AzCliClientAdapter
from vibey.infrastructure.engine.services.cloud_client_selector import CloudClientSelector
from vibey.infrastructure.engine.services.measuring_ollama_transport import (
    MeasuringOllamaTransport,
)
from vibey.infrastructure.engine.services.open_stack_cli_adapter import OpenStackCliAdapter
from vibey.infrastructure.engine.services.urllib_ollama_transport import UrllibOllamaTransport

pytestmark = pytest.mark.integration
# Typer force-enables rich ANSI styling whenever GITHUB_ACTIONS is set
# (typer/rich_utils.py), which CI always has and a local shell never does.
# That embeds escape codes inside option names, breaking plain substring
# checks against --help output -- disable it the way Typer itself exposes.
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


async def _interrupted() -> None:
    raise KeyboardInterrupt


class _ScriptedWakeup(InMemoryJobReadyNotifier):
    """Answers every wait at once, after running what the test wants to happen during it."""

    def __init__(self, on_wait: Callable[[], Awaitable[None]] | None) -> None:
        super().__init__()
        self._on_wait = on_wait
        self.waited = 0

    async def wait_for_job_ready(self, project_id: UUID | None, *, timeout: timedelta) -> bool:
        self.waited += 1
        if self._on_wait is not None:
            await self._on_wait()
        return True


class _ComposedWithFakeWakeup:
    """The real composition with the job-ready wakeup replaced by a fake."""

    def __init__(self, on_wait: Callable[[], Awaitable[None]] | None = None) -> None:
        self.apps = 0
        self.notifier = _ScriptedWakeup(on_wait)
        self.wakeup = InMemoryJobWakeupOpener(self.notifier)
        self.composition = CliComposition(open_app=self.open_app)

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with BootstrapSupport.build_app() as resources:
            self.apps += 1
            yield dataclasses.replace(resources, wakeup=self.wakeup)


@pytest.fixture(autouse=True)
def _a_person_is_at_the_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    """`vibey watch` takes over the screen only on a terminal; these tests drive that path."""
    monkeypatch.setattr("vibey.cli.engine.controllers.main.Main._on_a_terminal", lambda: True)


@pytest.fixture(autouse=True)
def _database_security_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests run as the schema's owner, and whether the local server accepts a
    password-less connection depends on the machine. ADR-0055's database checks are
    tested on their own (tests/cli/test_doctor_database.py); here they pass."""
    from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
    from vibey.infrastructure.engine.services.database_security_checks import DatabaseSecurityChecks

    async def passing(self: object, conn: object, dsn: str) -> tuple[ClusterCheck, ...]:
        return (
            ClusterCheck("ledger-guard", True, "stub"),
            ClusterCheck("local-auth", True, "stub"),
        )

    monkeypatch.setattr(DatabaseSecurityChecks, "run", passing)

    # Whether the app database admits a password-less login depends on the machine too;
    # the probe is tested on its own (tests/infrastructure/db/test_passwordless_reach.py).
    from vibey.infrastructure.engine.models.passwordless_reach_finding import (
        PasswordlessReachFinding,
    )
    from vibey.infrastructure.engine.models.reach_verdict import ReachVerdict
    from vibey.infrastructure.engine.repositories.passwordless_reach_probe import (
        PasswordlessReachProbe,
    )

    async def refused(self: object, dsn: str) -> PasswordlessReachFinding:
        return PasswordlessReachFinding(ReachVerdict.PASS, "stub")

    monkeypatch.setattr(PasswordlessReachProbe, "probe", refused)


@pytest.fixture(autouse=True)
async def _use_test_database(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[None]:
    """An empty schema for each test, and the worker's migrated one back afterwards, so no
    later test on this worker depends on whether this one migrated (vibey#1961)."""
    url = os.environ.get(
        "VIBEY_TEST_DATABASE_URL",
        f"postgresql://{os.environ.get('USER', 'postgres')}@localhost:5432/vibey_test",
    )
    monkeypatch.setenv("VIBEY_PG_URL", url)

    scratch = ScratchSchema(
        url, TestDatabaseRoles.from_environ(os.environ), BootstrapSupport.migrations_dir()
    )
    async with scratch.emptied():
        yield


async def _seed_status_project(tmp_path: Path) -> UUID:
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "ops-status-proj",
            tmp_path,
            max_cycles=5,
            config={"project": {"name": "ops-status-proj"}},
        )
        health_repo = resources.engine_health_repo
        await health_repo.upsert(
            EngineHealthRecord(
                project_id=project.project_id,
                engine_id=EngineId.CLAUDELOOP,
                installed=True,
                version="1.0.0",
                conformance_ok=True,
                conformance_at=datetime.now(UTC),
                auth_ok_at=datetime.now(UTC),
                circuit=CircuitState.CLOSED,
                capacity_state=None,
                resets_at=None,
                probe_next_at=None,
                probe_attempt=0,
                consecutive_fail=0,
                ewma_failure=0.0,
                cost_usd_cycle=1.50,
                selected_count=3,
            )
        )
        await resources.jobs.enqueue(
            EnqueueRequest(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.INTAKE,
                kind="design.interview",
                idempotency_key=Job.idempotency_key(
                    project.project_id, project.cycle, "design.interview", "1"
                ),
                requirement={},
            )
        )
        return project.project_id


def test_status_command_text_and_json(tmp_path: Path) -> None:
    project_id = asyncio.run(_seed_status_project(tmp_path))

    # Test text output
    res_text = runner.invoke(Main.app, ["status", str(project_id)])
    assert res_text.exit_code == 0, res_text.output
    assert "ops-status-proj" in res_text.stdout
    assert "INTAKE" in res_text.stdout
    assert "claudeloop" in res_text.stdout

    # Test JSON output
    res_json = runner.invoke(Main.app, ["status", "--json", str(project_id)])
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


async def _seed_engines_project(tmp_path: Path) -> UUID:
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "ops-engines-proj",
            tmp_path,
            max_cycles=5,
            config={"project": {"name": "ops-engines-proj"}},
        )
        health_repo = resources.engine_health_repo
        await health_repo.upsert(
            EngineHealthRecord(
                project_id=project.project_id,
                engine_id=EngineId.CLAUDELOOP,
                installed=True,
                version="1.0.0",
                conformance_ok=True,
                conformance_at=datetime.now(UTC),
                auth_ok_at=datetime.now(UTC),
                circuit=CircuitState.CLOSED,
                capacity_state=None,
                resets_at=None,
                probe_next_at=None,
                probe_attempt=0,
                consecutive_fail=0,
                ewma_failure=0.0,
                cost_usd_cycle=2.00,
                selected_count=5,
            )
        )
        return project.project_id


def test_engines_command(tmp_path: Path) -> None:
    project_id = asyncio.run(_seed_engines_project(tmp_path))
    res = runner.invoke(Main.app, ["engines", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "claudeloop" in res.stdout
    assert "closed" in res.stdout
    assert "$2.00" in res.stdout


async def _seed_cost_project(tmp_path: Path, config: dict[str, object] | None = None) -> UUID:
    """A project whose spend is in the ledger -- $2.50 over one BUILD turn and
    $0.75 over one DESIGN turn -- while its engine_health row still says $0,
    the way it does in production today (issue #209)."""
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "ops-cost-proj",
            tmp_path,
            max_cycles=5,
            config={"project": {"name": "ops-cost-proj"}, **(config or {})},
        )
        health_repo = resources.engine_health_repo
        await health_repo.upsert(
            EngineHealthRecord(
                project_id=project.project_id,
                engine_id=EngineId.CLAUDELOOP,
                installed=True,
                version="1.0.0",
                conformance_ok=True,
                conformance_at=datetime.now(UTC),
                auth_ok_at=datetime.now(UTC),
                circuit=CircuitState.CLOSED,
                capacity_state=None,
                resets_at=None,
                probe_next_at=None,
                probe_attempt=0,
                consecutive_fail=0,
                ewma_failure=0.0,
                cost_usd_cycle=0.0,
                selected_count=4,
            )
        )
        spend = (
            (Phase.BUILD, EventKind.TURN_COMPLETED, {"verdict": "Done", "cost_usd": 2.5}),
            (Phase.DESIGN, EventKind.BUDGET_SPENT, {"dollars": 0.75, "turns": 1}),
        )
        for n, (phase, kind, payload) in enumerate(spend):
            await resources.ledger.append(
                LedgerEventDraft(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=phase,
                    kind=kind,
                    engine_id=None,
                    job_id=None,
                    causation_id=None,
                    correlation_id=project.project_id,
                    provenance=Provenance.TRUSTED,
                    produced_at=datetime.now(UTC),
                    payload=payload,
                    digest=f"cost-digest-{n}",
                )
            )
        return project.project_id


def test_cost_command_shows_the_enforced_caps_and_the_ledger_spend(tmp_path: Path) -> None:
    """The bug this guards (#210): `vibey cost` printed caps from a `budget`
    key nothing writes, so a project capped at $10 was shown "$40.00", and
    its spend came from engine_health, which is $0 in production."""
    project_id = asyncio.run(
        _seed_cost_project(tmp_path, {"max_cycle_dollars": 10.0, "max_cycle_turns": 50})
    )
    res = runner.invoke(Main.app, ["cost", str(project_id)])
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


def test_cost_command_uncapped_ignores_the_legacy_budget_table(tmp_path: Path) -> None:
    project_id = asyncio.run(
        _seed_cost_project(
            tmp_path,
            {"budget": {"max_dollars_per_cycle": 40.0, "max_dollars_total": 250.0}},
        )
    )
    res = runner.invoke(Main.app, ["cost", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "Cycle dollar cap: none (uncapped)" in res.stdout
    assert "Cycle turn cap:   none" in res.stdout
    assert "$40.00" not in res.stdout
    assert "$250.00" not in res.stdout


def test_cost_command_says_when_the_cap_has_tripped(tmp_path: Path) -> None:
    project_id = asyncio.run(_seed_cost_project(tmp_path, {"max_cycle_dollars": 3}))
    res = runner.invoke(Main.app, ["cost", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "Cycle dollar cap: $3.00" in res.stdout
    assert "Cap reached: the next BUILD session parks a budget_exhausted gate." in res.stdout


async def _seed_ledger_project(tmp_path: Path) -> UUID:
    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create(
            "ops-ledger-proj",
            tmp_path,
            max_cycles=5,
            config={"project": {"name": "ops-ledger-proj"}},
        )
        await resources.ledger.append(
            LedgerEventDraft(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.INTAKE,
                kind=EventKind.QUESTION_ASKED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=project.project_id,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload={"question_id": "q1", "text": "What is the goal?"},
                digest="test-digest-1",
            )
        )
        await resources.ledger.append(
            LedgerEventDraft(
                project_id=project.project_id,
                cycle=project.cycle,
                phase=Phase.INTAKE,
                kind=EventKind.ANSWER_GIVEN,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=project.project_id,
                provenance=Provenance.TRUSTED,
                produced_at=datetime.now(UTC),
                payload={"question_id": "q1", "answer": "Build a notes app"},
                digest="test-digest-2",
            )
        )
        return project.project_id


def test_ledger_show_command(tmp_path: Path) -> None:
    project_id = asyncio.run(_seed_ledger_project(tmp_path))
    res = runner.invoke(Main.app, ["ledger", "show", str(project_id)])
    assert res.exit_code == 0, res.output
    assert "QuestionAsked" in res.stdout
    assert "AnswerGiven" in res.stdout
    assert "#1" in res.stdout
    assert "#2" in res.stdout


def test_watch_command_with_no_projects() -> None:
    """Watch command exits gracefully when no projects exist."""
    from unittest.mock import AsyncMock, patch

    # Mock the TUI app so it doesn't actually start
    with patch("vibey.tui.engine.services.vibey_dashboard_app.VibeyDashboardApp") as mock_app:
        mock_app.return_value.run_async = AsyncMock()
        res = runner.invoke(Main.app, ["watch"])
        assert res.exit_code == 1, res.output
        assert "no projects found" in res.output


def test_watch_command_with_unknown_project_id() -> None:
    """Watch command exits gracefully for unknown project ID."""
    from unittest.mock import AsyncMock, patch
    from uuid import uuid4

    unknown_id = uuid4()
    with patch("vibey.tui.engine.services.vibey_dashboard_app.VibeyDashboardApp") as mock_app:
        mock_app.return_value.run_async = AsyncMock()
        res = runner.invoke(Main.app, ["watch", str(unknown_id)])
        assert res.exit_code == 1, res.output
        assert "unknown project" in res.output


# ── "use latest" paths ──────────────────────────────────────────────────────


def test_status_uses_latest_project_when_no_id_given(tmp_path: Path) -> None:
    asyncio.run(_seed_status_project(tmp_path))
    res = runner.invoke(Main.app, ["status"])
    assert res.exit_code == 0, res.output
    assert "ops-status-proj" in res.stdout


def test_status_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["status"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_engines_uses_latest_project_when_no_id_given(tmp_path: Path) -> None:
    asyncio.run(_seed_engines_project(tmp_path))
    res = runner.invoke(Main.app, ["engines"])
    assert res.exit_code == 0, res.output
    assert "claudeloop" in res.stdout


def test_engines_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["engines"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_engines_with_no_engines_recorded(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("empty-eng", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["engines", str(pid)])
    assert res.exit_code == 0, res.output
    assert "no engines recorded" in res.output


def test_cost_uses_latest_project_when_no_id_given(tmp_path: Path) -> None:
    asyncio.run(_seed_cost_project(tmp_path))
    res = runner.invoke(Main.app, ["cost"])
    assert res.exit_code == 0, res.output
    assert "ops-cost-proj" in res.stdout
    assert "Cycle dollar cap: none (uncapped)" in res.stdout


def test_cost_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["cost"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_cost_unknown_project_exits_with_error() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["cost", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_ledger_no_subcommand_shows_help() -> None:
    res = runner.invoke(Main.app, ["ledger"])
    assert res.exit_code == 0
    assert "show" in res.output.lower()


def test_ledger_show_uses_latest_project_when_no_id_given(tmp_path: Path) -> None:
    asyncio.run(_seed_ledger_project(tmp_path))
    res = runner.invoke(Main.app, ["ledger", "show"])
    assert res.exit_code == 0, res.output
    assert "QuestionAsked" in res.stdout


def test_ledger_show_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["ledger", "show"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_ledger_show_with_phase_filter(tmp_path: Path) -> None:
    pid = asyncio.run(_seed_ledger_project(tmp_path))
    res = runner.invoke(Main.app, ["ledger", "show", str(pid), "--phase", "intake"])
    assert res.exit_code == 0, res.output
    assert "INTAKE" in res.stdout


def test_ledger_show_with_kind_filter(tmp_path: Path) -> None:
    pid = asyncio.run(_seed_ledger_project(tmp_path))
    res = runner.invoke(Main.app, ["ledger", "show", str(pid), "--kind", "QuestionAsked"])
    assert res.exit_code == 0, res.output
    assert "QuestionAsked" in res.stdout
    assert "AnswerGiven" not in res.stdout
    by_name = runner.invoke(Main.app, ["ledger", "show", str(pid), "--kind", "answer_given"])
    assert "AnswerGiven" in by_name.stdout
    assert "QuestionAsked" not in by_name.stdout
    assert by_name.stderr == ""


async def _seed_ledger_project_with_a_newer_kind(tmp_path: Path) -> UUID:
    pid = await _seed_ledger_project(tmp_path)
    async with (
        asyncpg.create_pool(BootstrapSupport.database_url()) as pool,
        pool.acquire() as conn,
    ):
        # A newer vibey's appender, through the same SQL function.
        await conn.execute(
            "SELECT append_event($1, 1, 'intake', 'FutureKindX', NULL, NULL, NULL, $1, "
            "'agent', now(), '{}'::jsonb, 'test-digest-3')",
            pid,
        )
    return pid


def test_ledger_show_reads_a_kind_this_vibey_does_not_know(tmp_path: Path) -> None:
    """vibey#275: one row a newer vibey wrote used to crash `ledger show`."""
    pid = asyncio.run(_seed_ledger_project_with_a_newer_kind(tmp_path))

    res = runner.invoke(Main.app, ["ledger", "show", str(pid)])
    assert res.exit_code == 0, res.output
    assert "[INTAKE] FutureKindX" in res.stdout

    only = runner.invoke(Main.app, ["ledger", "show", str(pid), "--kind", "FutureKindX"])
    assert only.exit_code == 0, only.output
    assert "#3" in only.stdout
    assert "QuestionAsked" not in only.stdout
    assert "'FutureKindX' is not an event kind this vibey knows" in only.stderr


def test_ledger_show_refuses_an_empty_kind_before_connecting() -> None:
    res = runner.invoke(Main.app, ["ledger", "show", "--kind", " "])
    assert res.exit_code == 2
    assert "unknown event kind" in res.output


def test_status_with_no_engines_shows_no_engines_message(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("no-eng-proj", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["status", str(pid)])
    assert res.exit_code == 0, res.output
    assert "no engines recorded" in res.output


# ── deploy commands without project_id and with unknown project ─────────────


def test_deploy_status_uses_latest_project(tmp_path: Path) -> None:
    from tests.cli.test_deploy_cli import _seed_deploy_project

    asyncio.run(_seed_deploy_project(tmp_path))
    res = runner.invoke(Main.app, ["deploy", "status"])
    assert res.exit_code == 0, res.output
    assert "deploy-cli-proj" in res.stdout


def test_deploy_status_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["deploy", "status"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_status_unknown_project() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["deploy", "status", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_deploy_inspect_uses_latest_project(tmp_path: Path) -> None:
    from tests.cli.test_deploy_cli import _seed_deploy_project

    asyncio.run(_seed_deploy_project(tmp_path))
    res = runner.invoke(Main.app, ["deploy", "inspect"])
    assert res.exit_code == 0, res.output
    assert "spec_id" in res.output


def test_deploy_inspect_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["deploy", "inspect"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_inspect_unknown_project() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["deploy", "inspect", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_deploy_plan_uses_latest_project(tmp_path: Path) -> None:
    from tests.cli.test_deploy_cli import _seed_deploy_project

    asyncio.run(_seed_deploy_project(tmp_path))
    res = runner.invoke(Main.app, ["deploy", "plan"])
    assert res.exit_code == 0, res.output
    assert "Plan Evaluation" in res.output


def test_deploy_plan_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["deploy", "plan"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_plan_unknown_project() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["deploy", "plan", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_deploy_cancel_uses_latest_project(tmp_path: Path) -> None:
    from tests.cli.test_deploy_cli import _seed_deploy_project

    asyncio.run(_seed_deploy_project(tmp_path))
    res = runner.invoke(Main.app, ["deploy", "cancel"])
    assert res.exit_code == 0, res.output
    assert "cancelled" in res.output.lower()


def test_deploy_cancel_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["deploy", "cancel"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_cancel_unknown_project() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["deploy", "cancel", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


def test_deploy_rollback_uses_latest_project(tmp_path: Path) -> None:
    from tests.cli.test_deploy_cli import _seed_deploy_project

    asyncio.run(_seed_deploy_project(tmp_path))
    res = runner.invoke(Main.app, ["deploy", "rollback"])
    assert res.exit_code == 0, res.output
    assert "rollback" in res.output.lower()


def test_deploy_rollback_no_projects_exits_with_error() -> None:
    res = runner.invoke(Main.app, ["deploy", "rollback"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_deploy_rollback_unknown_project() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["deploy", "rollback", str(uuid4())])
    assert res.exit_code == 1
    assert "unknown project" in res.output


# ── _work_once and _enqueue_design error paths ──────────────────────────────


def test_work_once_unknown_project() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["work", str(uuid4())])
    assert res.exit_code != 0


def test_work_once_unknown_provider(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("prov-test", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["work", str(pid), "--provider", "nonexistent"])
    assert res.exit_code != 0


def test_work_once_visual_phase_rejects_an_unknown_provider(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("vis-test", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.VISUAL_DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["work", str(pid), "--provider", "nonexistent"])
    assert res.exit_code == 3, res.output
    assert "provider must be 'scripted', 'claudeloop', or 'gptossloop'" in res.output


def test_work_once_claudeloop_provider(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("cl-test", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["work", str(pid), "--provider", "claudeloop"])
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_work_once_claudeloop_session_is_told_it_has_no_web_and_its_search_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """SP-LOOPS Phase 6: the one-shot `vibey work --provider claudeloop` DESIGN session is given
    no web grant, so, like the worker's own DESIGN session, it is told so in exactly one name,
    `VIBEY_WEB_STATE=none:not-given`. A `vibey search` or `vibey fetch` it runs then says why and
    exits 78, rather than searching the local SearXNG in its own process as a person's would."""
    from vibey.cli.engine.services.web import Web
    from vibey.domain.engine.models.session_web_state import SessionWebState

    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("cl-web", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    environments: list[object] = []
    import vibey.infrastructure.engine.services.claude_loop_process_factory as factory_module
    from vibey.infrastructure.engine.services.async_subprocess_executor import (
        AsyncSubprocessExecutor,
    )

    real = AsyncSubprocessExecutor

    def recording(environment: object, **kwargs: object) -> object:
        environments.append(environment)
        return real(environment, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(factory_module, "AsyncSubprocessExecutor", recording)
    monkeypatch.setenv("WEBSEARCH_SEARXNG_URL", "http://127.0.0.1:18081/fake-searxng")
    monkeypatch.setenv("VIBEY_SEARXNG_URL", "http://127.0.0.1:18080/fake-searxng")
    pid = asyncio.run(seed())

    res = runner.invoke(Main.app, ["work", str(pid), "--provider", "claudeloop"])

    assert res.exit_code == 0, res.output
    (environment,) = environments
    env = environment.build()  # type: ignore[attr-defined]
    assert env["VIBEY_WEB_STATE"] == "none:not-given"
    assert {name for name in env if name.startswith("VIBEY_")} == {"VIBEY_WEB_STATE"}
    assert not [name for name in env if name.startswith("WEBSEARCH_") or "SEARXNG" in name]

    def never_opened(request: object, timeout: float) -> object:
        raise AssertionError("a session never searches in its own process")

    def no_hub(access: object) -> object:
        raise AssertionError("a session with no web is given no hub")

    class NeverFetches:
        def fetch(self, url: str, *, max_chars: int | None = None) -> object:
            raise AssertionError("a session never fetches in its own process")

    capsys.readouterr()
    assert Web.run_search("q", None, False, environ=env, opener=never_opened, hub=no_hub) == 78  # type: ignore[arg-type]
    assert capsys.readouterr().out == (
        f"error: web search is unavailable in this session: {SessionWebState.NOT_GIVEN}\n"
    )
    fetched = Web.run_fetch(
        "https://a.example/",
        None,
        False,
        environ=env,
        fetcher=NeverFetches(),
        hub=no_hub,  # type: ignore[arg-type]
    )
    assert fetched == 78
    assert capsys.readouterr().out == (
        f"error: fetching a web page is unavailable in this session: {SessionWebState.NOT_GIVEN}\n"
    )


def test_work_once_qwenloop_provider(tmp_path: Path) -> None:
    """--provider qwenloop (8.a's sovereign path) on the one-shot `work` command, with
    no VIBEY_EVIDENCE_DIR set — mirrors test_work_once_claudeloop_provider."""

    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create(
                "qwenloop-work-test", tmp_path, max_cycles=1, config={}
            )
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    from unittest.mock import patch

    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("VIBEY_EVIDENCE_DIR", None)
        res = runner.invoke(Main.app, ["work", str(pid), "--provider", "qwenloop"])
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_work_once_qwenloop_provider_picks_up_evidence_dir(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create(
                "qwenloop-work-evidence", tmp_path, max_cycles=1, config={}
            )
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    from unittest.mock import patch

    evidence_dir = tmp_path / "evidence"
    evidence_dir.mkdir()
    with patch.dict(os.environ, {"VIBEY_EVIDENCE_DIR": str(evidence_dir)}):
        res = runner.invoke(Main.app, ["work", str(pid), "--provider", "qwenloop"])
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_enqueue_design_unknown_project() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["design", "resume", str(uuid4())])
    assert res.exit_code != 0


def test_enqueue_design_wrong_phase(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("phase-test", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(p.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["design", "resume", str(pid)])
    assert res.exit_code != 0


def test_accept_design_unknown_project() -> None:
    from uuid import uuid4

    res = runner.invoke(Main.app, ["design", "accept", str(uuid4())])
    assert res.exit_code != 0


def test_accept_design_with_spec_json(tmp_path: Path) -> None:
    import json as _json

    spec_json = tmp_path / "spec.json"
    spec_data = {
        "objective": "Ship",
        "constraints": [{"text": "Offline", "kind": "hard"}],
        "non_goals": [],
        "criteria": [
            {
                "criterion_id": "AC-1",
                "given": "input",
                "when": "run",
                "then": "output",
                "fit": "passes",
            }
        ],
        "nfrs": [],
        "walking_skeleton": "path",
    }
    spec_json.write_text(_json.dumps(spec_data))

    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create(
                "spec-accept", tmp_path / "repo", max_cycles=1, config={}
            )
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["design", "accept", str(pid), "--spec-json", str(spec_json)])
    assert res.exit_code == 0, res.output
    assert "accepted design" in res.output


# ── watch command with real project ──────────────────────────────────────────


def test_watch_with_replay(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock, patch

    pid = asyncio.run(_seed_ledger_project(tmp_path))
    with patch("vibey.tui.engine.services.vibey_replay_app.VibeyReplayApp") as mock_replay:
        mock_replay.return_value.run_async = AsyncMock()
        res = runner.invoke(Main.app, ["watch", str(pid), "--replay"])
        assert res.exit_code == 0, res.output
        mock_replay.assert_called_once()


def test_watch_with_latest_project(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock, patch

    asyncio.run(_seed_status_project(tmp_path))
    with patch("vibey.tui.engine.services.vibey_dashboard_app.VibeyDashboardApp") as mock_app_cls:
        mock_app_cls.return_value.run_async = AsyncMock()
        res = runner.invoke(Main.app, ["watch"])
        assert res.exit_code == 0, res.output
        mock_app_cls.assert_called_once()


def test_watch_with_explicit_project(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock, patch

    pid = asyncio.run(_seed_status_project(tmp_path))
    with patch("vibey.tui.engine.services.vibey_dashboard_app.VibeyDashboardApp") as mock_app_cls:
        mock_app_cls.return_value.run_async = AsyncMock()
        res = runner.invoke(Main.app, ["watch", str(pid)])
        assert res.exit_code == 0, res.output
        mock_app_cls.assert_called_once()


# ── deploy status/inspect branch coverage ────────────────────────────────────


def test_deploy_status_no_deployment_events(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("no-dep-ev", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["deploy", "status", str(pid)])
    assert res.exit_code == 0, res.output
    assert "(none)" in res.output


def test_deploy_status_event_without_endpoint(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("no-endpoint", tmp_path, max_cycles=1, config={})
            await resources.ledger.append(
                LedgerEventDraft(
                    project_id=p.project_id,
                    cycle=p.cycle,
                    phase=Phase.INTAKE,
                    kind=EventKind.ARTIFACT_PRODUCED,
                    engine_id=None,
                    job_id=None,
                    causation_id=None,
                    correlation_id=p.project_id,
                    provenance=Provenance.TRUSTED,
                    produced_at=datetime.now(UTC),
                    payload={
                        "artifact_type": "deployment_verification",
                        "outputs": {"status": "ok"},
                    },
                    digest="test",
                )
            )
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["deploy", "status", str(pid)])
    assert res.exit_code == 0, res.output
    assert "(none)" in res.output


def test_deploy_inspect_no_spec_events(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("no-spec-ev", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["deploy", "inspect", str(pid)])
    assert res.exit_code == 0, res.output
    assert "default" in res.output


# ── doctor command ────────────────────────────────────────────────────────────


def test_doctor_basic_lists_all_engines() -> None:
    res = runner.invoke(Main.app, ["doctor"])
    assert res.exit_code == 0, res.output
    assert "claudeloop" in res.output
    assert "postgresql" in res.output


def test_doctor_prints_the_supervisor_and_fails_on_its_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1189: a supervisor nothing runs is said out loud; a FAIL line fails the doctor."""
    res = runner.invoke(Main.app, ["doctor"])
    assert res.exit_code == 0, res.output
    assert "WARN supervisor-worker" in res.output

    class _Failing:
        def doctor_lines(self) -> tuple[list[str], bool]:
            return ["FAIL supervisor-worker      installed but stopped"], False

    monkeypatch.setattr(
        "vibey.cli.engine.services.supervisor_command.SupervisorCommand.supervisor",
        Mock(return_value=_Failing()),
    )
    res = runner.invoke(Main.app, ["doctor"])
    assert res.exit_code == 1
    assert "FAIL supervisor-worker" in res.output


def test_doctor_prints_host_health_and_fails_on_its_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The machine's weekly health record is said out loud; a FAIL line fails the doctor."""
    res = runner.invoke(Main.app, ["doctor"])
    assert res.exit_code == 0, res.output
    assert "WARN host-health" in res.output

    class _Failing:
        def doctor_lines(self) -> tuple[list[str], bool]:
            return ["FAIL host-health           no host-health record"], False

    monkeypatch.setattr(
        "vibey.cli.engine.services.host_health_doctor.HostHealthDoctor.host_health",
        Mock(return_value=_Failing()),
    )
    res = runner.invoke(Main.app, ["doctor"])
    assert res.exit_code == 1
    assert "FAIL host-health" in res.output


def test_install_rejects_an_unknown_dependency() -> None:
    res = runner.invoke(Main.app, ["install", "--only", "no-such-dependency"])

    assert res.exit_code == 2
    assert "known:" in res.output


def test_install_postgres_reports_success() -> None:
    from unittest.mock import patch

    from vibey.infrastructure.engine.models.postgres_install_result import PostgresInstallResult
    from vibey.infrastructure.engine.models.postgres_version import PostgresVersion

    status = PostgresStatus(
        installed=True,
        running=True,
        supported=True,
        version=PostgresVersion(18, 4),
        detail="PostgreSQL 18.4 is accepting local connections",
    )
    result = PostgresInstallResult(
        ok=True, changed=True, detail="installed", status=status, commands=()
    )
    with patch("vibey.cli.engine.controllers.main.PostgresLocalService") as service_cls:
        service_cls.return_value.install.return_value = result
        res = runner.invoke(Main.app, ["install", "--postgres"])

    assert res.exit_code == 0, res.output
    service_cls.return_value.install.assert_called_once_with()
    assert "READY" in res.output
    assert "VIBEY_PG_URL" in res.output


def test_install_postgres_reports_failure() -> None:
    from unittest.mock import patch

    from vibey.infrastructure.engine.models.postgres_install_result import PostgresInstallResult

    status = PostgresStatus(False, False, False, None, "no package manager")
    result = PostgresInstallResult(
        ok=False, changed=False, detail="no package manager", status=status, commands=()
    )
    with patch("vibey.cli.engine.controllers.main.PostgresLocalService") as service_cls:
        service_cls.return_value.install.return_value = result
        res = runner.invoke(Main.app, ["install", "--postgres"])

    assert res.exit_code == 1
    assert "no package manager" in res.output


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (PostgresStatus(True, False, False, None, "unsupported"), "UNSUPPORTED"),
        (PostgresStatus(True, False, True, None, "stopped"), "NOT READY"),
    ],
)
def test_postgres_status_line_reports_unready_states(status: PostgresStatus, expected: str) -> None:
    from vibey.cli.engine.controllers.main import Main

    assert expected in Main._postgres_status_line(status)


def test_doctor_can_install_postgres_explicitly() -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.infrastructure.engine.models.postgres_install_result import PostgresInstallResult
    from vibey.infrastructure.engine.models.postgres_version import PostgresVersion

    status = PostgresStatus(
        installed=True,
        running=True,
        supported=True,
        version=PostgresVersion(18, 4),
        detail="PostgreSQL 18.4 is accepting local connections",
    )
    result = PostgresInstallResult(True, True, "installed", status, ())
    with (
        patch("vibey.cli.engine.controllers.main.PostgresLocalService") as service_cls,
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=AsyncMock(return_value=PreflightResult(installed=True, version="1", auth_ok=True)),
        ),
    ):
        service_cls.return_value.install.return_value = result
        res = runner.invoke(Main.app, ["doctor", "--install-postgres", "--engine", "claudeloop"])

    assert res.exit_code == 0, res.output
    service_cls.return_value.install.assert_called_once_with()
    assert "postgresql" in res.output
    assert "READY" in res.output


def test_doctor_install_postgres_failure_exits_one() -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.infrastructure.engine.models.postgres_install_result import PostgresInstallResult

    status = PostgresStatus(False, False, False, None, "could not install")
    result = PostgresInstallResult(False, True, "could not install", status, ())
    with (
        patch("vibey.cli.engine.controllers.main.PostgresLocalService") as service_cls,
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=AsyncMock(return_value=PreflightResult(installed=True, version="1", auth_ok=True)),
        ),
    ):
        service_cls.return_value.install.return_value = result
        res = runner.invoke(Main.app, ["doctor", "--install-postgres", "--engine", "claudeloop"])

    assert res.exit_code == 1
    assert "could not install" in res.output


def test_cluster_doctor_rejects_local_postgres_install_flag() -> None:
    res = runner.invoke(Main.app, ["doctor", "--cluster", "--install-postgres"])

    assert res.exit_code == 2
    assert "local doctor" in res.output


def listed_engines(output: str) -> set[str]:
    """The engine names `doctor` LISTED, which is not the same as the words it printed.

    `"qwenloop" in res.output` is a claim about the whole report, and the report opens with
    the working directory. Run the suite from a checkout whose path happens to contain an
    engine's name -- `/private/tmp/.../lane/harness-T20a-qwenloop-shell-timeout-config`, say,
    which is exactly what a storm lane for that engine is called -- and the omission test
    fails against a substring of a filesystem path while the engine table is perfectly
    correct. The test was true about the output and wrong about the thing it names, and it
    will bite every lane whose slug mentions an engine.

    An engine row begins with the engine's name at column 0, so that is what is read.
    """
    return {line.split()[0] for line in output.splitlines() if line[:1].isalnum() and line.split()}


def test_doctor_lists_the_sovereign_engine_when_it_is_switched_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Doctrine 8.a makes the sovereign path the preferred way to run. The worker already
    honoured `VIBEY_FEATURE_QWENLOOP`, but `doctor` read DEFAULT_DESCRIPTORS directly — so
    the one command whose job is answering "is my engine healthy?" could not see the engine
    the operator was depending on, unless they already knew to ask for it by name. A
    preferred path you cannot inspect is not a preferred path.
    """
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "1")
    res = runner.invoke(Main.app, ["doctor"])
    assert res.exit_code == 0, res.output
    assert "qwenloop" in listed_engines(res.output)
    assert "claudeloop" in listed_engines(res.output)  # the paid engines are still listed


def test_doctor_omits_the_sovereign_engine_when_it_is_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "0")
    res = runner.invoke(Main.app, ["doctor"])
    assert res.exit_code == 0, res.output
    assert "qwenloop" not in listed_engines(res.output)


@pytest.mark.parametrize(
    "value, expected",
    [("1", True), ("true", True), ("YES", True), ("on", True), ("0", False), ("nope", False)],
)
def test_the_feature_flag_reads_the_environment_first(
    monkeypatch: pytest.MonkeyPatch, value: str, expected: bool
) -> None:
    from vibey.cli.engine.controllers.main import Main
    from vibey.domain.engine.models.engine_id import EngineId

    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", value)
    assert Main._local_engines_from_toml().enabled(EngineId.QWENLOOP) is expected


def test_the_feature_flag_falls_back_to_project_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Same resolver as the worker's, so the health check and the worker can never
    disagree about which engines exist."""
    from vibey.cli.engine.controllers.main import Main
    from vibey.domain.engine.models.engine_id import EngineId

    def on(engine_id: EngineId) -> bool:
        return Main._local_engines_from_toml(tmp_path).enabled(engine_id)

    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    monkeypatch.delenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", raising=False)
    assert on(EngineId.QWENLOOP) is False  # no config at all

    (tmp_path / "vibey.toml").write_text(
        "[features]\nqwenloop = true\nclaudeloop_local = true\n", encoding="utf-8"
    )
    assert on(EngineId.QWENLOOP) is True
    assert on(EngineId.CLAUDELOOP_LOCAL) is True

    (tmp_path / "vibey.toml").write_text("[features]\nqwenloop = false\n", encoding="utf-8")
    assert on(EngineId.QWENLOOP) is False

    (tmp_path / "vibey.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    assert on(EngineId.QWENLOOP) is False  # no features table

    # A malformed config reports "off" rather than crashing a health check.
    (tmp_path / "vibey.toml").write_text("this is not toml {{{", encoding="utf-8")
    assert on(EngineId.QWENLOOP) is False


def test_doctor_lists_claudeloop_local_when_it_is_switched_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The second local engine is as visible as the first: doctor lists it, and probes
    it with its profile -- the backend its runs will use, not an Anthropic login."""
    from unittest.mock import patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "1")
    monkeypatch.setenv("VIBEY_CLAUDELOOP_LOCAL_PROFILE", "ollama")
    seen: list[tuple[str, ...]] = []

    async def preflight(self):  # type: ignore[no-untyped-def]
        seen.append((self.descriptor.engine_id.value, *self.descriptor.doctor_args))
        return PreflightResult(installed=True, version="0.8.0", auth_ok=True)

    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=preflight,
    ):
        res = runner.invoke(Main.app, ["doctor"])

    assert res.exit_code == 0, res.output
    assert "claudeloop-local" in res.output
    assert ("claudeloop-local", "--profile", "ollama") in seen
    assert ("claudeloop",) in seen  # the paid engines are still listed


def test_doctor_omits_claudeloop_local_when_it_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "0")
    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=PreflightResult(installed=True, version="1", auth_ok=True)),
    ):
        res = runner.invoke(Main.app, ["doctor"])

    assert res.exit_code == 0, res.output
    assert "claudeloop-local" not in res.output


def test_doctor_can_be_asked_for_claudeloop_local_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    monkeypatch.delenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", raising=False)
    # The qwenloop switch notice prints ahead of the engine line, so an ambient
    # VIBEY_FEATURE_QWENLOOP would move the start of the output this asserts on.
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=PreflightResult(installed=True, version="1", auth_ok=True)),
    ):
        res = runner.invoke(Main.app, ["doctor", "--engine", "claudeloop-local"])

    assert res.exit_code == 0, res.output
    assert res.output.startswith("claudeloop-local")


def test_doctor_specific_engine() -> None:
    res = runner.invoke(Main.app, ["doctor", "--engine", "claudeloop"])
    assert res.exit_code == 0, res.output
    assert "claudeloop" in res.output


def test_doctor_unknown_engine() -> None:
    res = runner.invoke(Main.app, ["doctor", "--engine", "nonexistent"])
    assert res.exit_code == 1
    assert "Unknown engine: nonexistent\n" in res.output


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
def test_doctor_names_the_decision_that_retired_an_engine(retired: str) -> None:
    res = runner.invoke(Main.app, ["doctor", "--engine", retired])
    assert res.exit_code == 1
    assert f"Unknown engine: {retired} -- {retired} was retired by ADR-0078" in res.output


def test_doctor_no_detail_skips_detail_line() -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    fake_result = PreflightResult(installed=True, auth_ok=True, version="1.0.0", detail="")
    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=fake_result),
    ):
        res = runner.invoke(Main.app, ["doctor", "--engine", "claudeloop"])
    assert res.exit_code == 0, res.output
    assert "detail:" not in res.output
    assert "installed" in res.output


def test_doctor_shows_detail_when_present() -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    fake_result = PreflightResult(
        installed=False, auth_ok=False, version=None, detail="claude not found in PATH"
    )
    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=fake_result),
    ):
        res = runner.invoke(Main.app, ["doctor", "--engine", "claudeloop"])
    assert res.exit_code == 0, res.output
    assert "detail:" in res.output
    assert "claude not found in PATH" in res.output


def test_doctor_with_conformance() -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.conformance_check_result import ConformanceCheckResult
    from vibey.application.engine.contracts.conformance_report import ConformanceReport
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.domain.engine.models.engine_id import EngineId

    fake_report = ConformanceReport(
        engine_id=EngineId.CLAUDELOOP,
        checks=(
            ConformanceCheckResult(name="preflight", ok=True),
            ConformanceCheckResult(name="start_stop", ok=True),
        ),
    )
    # preflight() must also be mocked: the CLI only calls run_conformance
    # when preflight.installed is True, and a CI runner has no engine
    # binaries on PATH -- leaving this real makes the test pass only on a
    # machine that happens to have claudeloop installed.
    with (
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=AsyncMock(
                return_value=PreflightResult(installed=True, version="0.5.5", auth_ok=True)
            ),
        ),
        patch(
            "vibey.application.engine.services.conformance.Conformance.run_conformance",
            new=AsyncMock(return_value=fake_report),
        ),
    ):
        res = runner.invoke(Main.app, ["doctor", "--conformance", "--engine", "claudeloop"])
    assert res.exit_code == 0, res.output
    assert "PASS" in res.output


def test_doctor_with_conformance_failure() -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.conformance_check_result import ConformanceCheckResult
    from vibey.application.engine.contracts.conformance_report import ConformanceReport
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.domain.engine.models.engine_id import EngineId

    fake_report = ConformanceReport(
        engine_id=EngineId.CLAUDELOOP,
        checks=(
            ConformanceCheckResult(name="preflight", ok=True),
            ConformanceCheckResult(name="start_stop", ok=False, detail="timed out"),
        ),
    )
    with (
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=AsyncMock(
                return_value=PreflightResult(installed=True, version="0.5.5", auth_ok=True)
            ),
        ),
        patch(
            "vibey.application.engine.services.conformance.Conformance.run_conformance",
            new=AsyncMock(return_value=fake_report),
        ),
    ):
        res = runner.invoke(Main.app, ["doctor", "--conformance", "--engine", "claudeloop"])
    assert res.exit_code == 1
    assert "FAIL" in res.output
    assert "timed out" in res.output


def _doctor_conformance_with_poll_env(poll_env: str) -> tuple[Result, AsyncMock]:
    """Run `doctor --conformance` against a faked engine with `VIBEY_CONFORMANCE_POLL_SECONDS`
    set as given; returns the CLI result and the `run_conformance` mock it called."""
    from unittest.mock import patch

    from vibey.application.engine.contracts.conformance_check_result import ConformanceCheckResult
    from vibey.application.engine.contracts.conformance_report import ConformanceReport
    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.domain.engine.models.engine_id import EngineId

    conformance = AsyncMock(
        return_value=ConformanceReport(
            engine_id=EngineId.CLAUDELOOP,
            checks=(ConformanceCheckResult(name="preflight", ok=True),),
        )
    )
    with (
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=AsyncMock(
                return_value=PreflightResult(installed=True, version="0.5.5", auth_ok=True)
            ),
        ),
        patch(
            "vibey.application.engine.services.conformance.Conformance.run_conformance",
            new=conformance,
        ),
    ):
        res = runner.invoke(
            Main.app,
            ["doctor", "--conformance", "--engine", "claudeloop"],
            env={"VIBEY_CONFORMANCE_POLL_SECONDS": poll_env},
        )
    return res, conformance


def test_doctor_conformance_waits_the_default_window_when_none_is_declared() -> None:
    from vibey.application.engine.services.conformance import Conformance

    res, conformance = _doctor_conformance_with_poll_env("")
    assert res.exit_code == 0, res.output
    assert conformance.await_args is not None
    assert (
        conformance.await_args.kwargs["run_dir_poll_seconds"]
        == Conformance.DEFAULT_RUN_DIR_POLL_SECONDS
    )


def test_doctor_conformance_waits_the_window_the_operator_declared() -> None:
    res, conformance = _doctor_conformance_with_poll_env("420")
    assert res.exit_code == 0, res.output
    assert conformance.await_args is not None
    assert conformance.await_args.kwargs["run_dir_poll_seconds"] == 420.0


def test_doctor_conformance_refuses_a_bad_window_before_touching_an_engine() -> None:
    res, conformance = _doctor_conformance_with_poll_env("soon")
    assert res.exit_code == 2
    assert "VIBEY_CONFORMANCE_POLL_SECONDS" in res.output
    conformance.assert_not_awaited()


def _doctor_with_ollama_line(env: dict[str, str]) -> tuple[Result, AsyncMock]:
    """Run `doctor` against a faked engine and a faked Ollama residency line."""
    from unittest.mock import patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    residency = AsyncMock(return_value="ollama   WARN: sentinel residency line")
    with (
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=AsyncMock(
                return_value=PreflightResult(installed=True, version="0.5.5", auth_ok=True)
            ),
        ),
        patch(
            "vibey.infrastructure.engine.services.ollama_residency.OllamaResidency.line",
            new=residency,
        ),
    ):
        res = runner.invoke(Main.app, ["doctor", "--engine", "claudeloop"], env=env)
    return res, residency


def test_doctor_says_what_ollama_is_holding_when_a_local_engine_is_on() -> None:
    res, residency = _doctor_with_ollama_line({"VIBEY_FEATURE_GPTOSSLOOP": "1"})
    assert "ollama   WARN: sentinel residency line" in res.output
    residency.assert_awaited_once()


def test_doctor_says_nothing_of_ollama_when_every_local_engine_is_off() -> None:
    res, residency = _doctor_with_ollama_line(
        {
            "VIBEY_FEATURE_GPTOSSLOOP": "0",
            "VIBEY_FEATURE_QWENLOOP": "0",
            "VIBEY_FEATURE_CLAUDELOOP_LOCAL": "0",
        }
    )
    assert "sentinel residency line" not in res.output
    residency.assert_not_awaited()


# ── worker command ────────────────────────────────────────────────────────────


@pytest.fixture()
def _fast_engine_preflight():  # type: ignore[no-untyped-def]
    """The worker's startup preflight sweep would otherwise spawn real
    engine subprocesses (doctor runs) in every worker CLI test."""
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=PreflightResult(installed=True, version="1.0.0", auth_ok=True)),
    ):
        yield


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_once_no_job(tmp_path: Path) -> None:
    async def seed_empty() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("empty-worker", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_ignore_sabbath_says_so_and_runs_through_the_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.cli.engine.services.sabbath import Sabbath
    from vibey.domain.gh.services.rest_window import RestWindow

    window = RestWindow(
        datetime(2026, 9, 25, 23, 23, tzinfo=UTC),
        datetime(2026, 9, 26, 23, 22, tzinfo=UTC),
        True,
        "computed sundown",
    )

    class _RestingGate:
        def hold(self) -> RestWindow:
            return window

        def describe(self) -> list[str]:
            return ["sabbath: enabled"]

        def location_resolved(self) -> bool:
            return True

    monkeypatch.setattr(Sabbath.sabbath(), "_factory", lambda: _RestingGate())

    async def seed_empty() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("ignore-sabbath", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once", "--ignore-sabbath"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "--ignore-sabbath given" in res.output
    assert window.resumes.isoformat() in res.output


def test_worker_auto_answer_refuses_to_serve_every_project() -> None:
    res = runner.invoke(Main.app, ["worker", "--auto-answer", "--all-projects"])
    assert res.exit_code == 2
    assert "use --project, not --all-projects" in res.output


def _run_worker_with_auto_answer(tmp_path: Path, sweep: AsyncMock, *args: str) -> Result:
    from unittest.mock import patch

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("auto-answer", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(_interrupted)
    with (
        patch(
            "vibey.application.engine.services.gate_auto_answer_sweep.GateAutoAnswerSweep.run",
            new=sweep,
        ),
    ):
        result = runner.invoke(Main.app, ["worker", "--auto-answer", *args], obj=wired.composition)
        assert wired.wakeup.opened == wired.wakeup.closed == 1
        return result


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_auto_answer_says_what_it_answered_and_when_its_limit_is_used(
    tmp_path: Path,
) -> None:
    from vibey.application.engine.contracts.auto_answered_gate import AutoAnsweredGate
    from vibey.application.engine.contracts.gate_auto_answer_report import GateAutoAnswerReport

    gate_id = uuid4()
    report = GateAutoAnswerReport(
        project_id=None,
        answered=(
            AutoAnsweredGate(
                project_id=uuid4(),
                gate_id=gate_id,
                gate_kind="escalation_exhausted",
                answer={"max_attempts": 10},
                waited_seconds=1.0,
            ),
        ),
        limit_reached=True,
    )
    sweep = AsyncMock(return_value=report)

    res = _run_worker_with_auto_answer(tmp_path, sweep, "--auto-answer-limit", "3")

    assert "auto-answer: on, up to 3 answers" in res.output
    assert f"auto-answer: answered escalation_exhausted gate {gate_id}" in res.output
    assert "the limit of 3 answers is used up" in res.output
    sweep.assert_awaited()


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_auto_answer_that_fails_is_reported_and_the_worker_keeps_going(
    tmp_path: Path,
) -> None:
    sweep = AsyncMock(side_effect=RuntimeError("the gates went away"))
    res = _run_worker_with_auto_answer(tmp_path, sweep)
    assert "gate auto-answers failed: the gates went away" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_says_where_web_search_reaches_at_startup(tmp_path: Path) -> None:
    async def seed_empty() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("web-search-line", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithFakeWakeup()
    configured = runner.invoke(
        Main.app,
        ["worker", "--once"],
        env={"VIBEY_SEARXNG_URL": "http://127.0.0.1:8081", "BRAVE_SEARCH_API_KEY": "fake-w"},
        obj=wired.composition,
    )
    plain = runner.invoke(
        Main.app, ["worker", "--once"], env={"VIBEY_SEARXNG_URL": ""}, obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 2
    assert (
        "web search: the local SearXNG at http://127.0.0.1:8081 first, for DESIGN research and"
        " the hub; engine sessions search only through the hub" in configured.output
    )
    assert "Brave backup configured via BRAVE_SEARCH_API_KEY" in configured.output
    assert "fake-w" not in configured.output
    assert "web search: the local SearXNG at http://127.0.0.1:28180 first" in plain.output
    assert "no Brave backup configured" in plain.output


def test_worker_refuses_to_start_when_brave_is_named_the_provider() -> None:
    result = runner.invoke(
        Main.app,
        ["worker", "--once"],
        env={"VIBEY_SEARCH_PROVIDER": "brave", "VIBEY_BRAVE_API_KEY": "fake-k"},
    )
    assert result.exit_code == 2
    assert "VIBEY_SEARCH_PROVIDER" in result.output and "backup" in result.output
    assert "fake-k" not in result.output


def test_worker_refuses_to_start_with_a_web_search_setting_it_cannot_read() -> None:
    result = runner.invoke(
        Main.app,
        ["worker", "--once"],
        env={"VIBEY_SEARCH_PROVIDER": "bing", "VIBEY_BRAVE_API_KEY": "k"},
    )
    assert result.exit_code == 2
    assert "VIBEY_SEARCH_PROVIDER" in result.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_once_with_job(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("worker-proj", tmp_path, max_cycles=1, config={})
            from vibey.domain.engine.services.job import Job

            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=p.project_id,
                    cycle=p.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(p.project_id, p.cycle, "test.work", "1"),
                    requirement={},
                )
            )
            return p.project_id

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "processed one job" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_drains_at_once_when_sigterm_arrived_during_startup(tmp_path: Path) -> None:
    """A signal delivered before the event loop existed still has to stop the worker.

    Linux discards SIGTERM sent to PID 1 while its disposition is still SIG_DFL -- it is
    not queued. A worker that only ever asks the event loop therefore never learns that
    Kubernetes asked it to stop, and runs to its grace period: two hours. Observed on
    minikube, where a pod deleted 0.2s after its container started sat out the whole
    window claiming jobs nobody was waiting for.

    So the latch armed at import is consulted once the real handler is in place. Note the
    worker is started WITHOUT `--once`: the point is that a long-lived worker stops, not
    that a single-shot one finishes.
    """

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("drain-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    from unittest.mock import patch

    class _AlreadyFired:
        fired = True

        def release(self) -> None:
            """The real handler is installed by now; nothing to hand back in a test."""

    wired = _ComposedWithFakeWakeup()
    with (
        patch(
            "vibey.cli.engine.services.sigterm_latch.SigtermLatch.sigterm_latch",
            Mock(return_value=_AlreadyFired()),
        ),
    ):
        res = runner.invoke(Main.app, ["worker"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1

    assert res.exit_code == 0, res.output
    assert "SIGTERM arrived during startup" in res.output
    assert "draining flag observed" in res.output
    # It must not have claimed anything on the way out.
    assert "processed one job" not in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_unknown_kind_burns_an_attempt(tmp_path: Path) -> None:
    """The dispatcher rejects unknown kinds as VIBEY failures -- the poison
    path is now a feature to assert, not the stub's silent ack."""

    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("poison-proj", tmp_path, max_cycles=1, config={})
            from vibey.domain.engine.services.job import Job

            job = await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=p.project_id,
                    cycle=p.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(p.project_id, p.cycle, "test.work", "1"),
                    requirement={},
                )
            )
            return job.id

    job_id = asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "processed one job" in res.output

    async def inspect() -> tuple[int, str]:
        async with BootstrapSupport.build_app() as resources:
            job = await resources.jobs.get(job_id)
            assert job is not None
            assert job.last_error is not None
            return job.attempts, str(job.last_error)

    attempts, error = asyncio.run(inspect())
    assert attempts == 1
    assert "no handler registered" in error


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_no_projects() -> None:

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.apps == 1 and wired.wakeup.opened == 0
    assert res.exit_code == 1
    assert "no projects found" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_continuous_processes_then_waits(tmp_path: Path) -> None:
    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            p = await resources.projects.create("cont-worker", tmp_path, max_cycles=1, config={})
            from vibey.domain.engine.services.job import Job

            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=p.project_id,
                    cycle=p.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(p.project_id, p.cycle, "test.work", "1"),
                    requirement={},
                )
            )

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup(_interrupted)
    res = runner.invoke(Main.app, ["worker"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert "processed one job" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_a_failing_reap_is_reported_and_the_worker_keeps_going(tmp_path: Path) -> None:
    """#1108 review, finding 8: one bad lease row raised out of `jobs.reap()` and killed
    the worker's drive loop. Both reaps are now guarded: reported, and the loop waits on."""

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("reap-fails", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    from unittest.mock import AsyncMock, patch

    wired = _ComposedWithFakeWakeup(_interrupted)
    with (
        patch(
            "vibey.infrastructure.engine.repositories.postgres_job_repository.PostgresJobRepository.reap",
            new=AsyncMock(side_effect=RuntimeError("a bad lease row")),
        ),
        patch(
            "vibey.application.engine.services.queue_reaper.QueueReaper.run_if_due",
            new=AsyncMock(side_effect=RuntimeError("the broker went away")),
        ),
        patch(
            "vibey.application.engine.services.gate_reminder.GateReminder.run_if_due",
            new=AsyncMock(side_effect=RuntimeError("the ledger went away")),
        ),
        patch(
            "vibey.application.engine.services.gate_timeout_sweep.GateTimeoutSweep.run_if_due",
            new=AsyncMock(side_effect=RuntimeError("the gates went away")),
        ),
    ):
        res = runner.invoke(Main.app, ["worker"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert "lease reap failed: a bad lease row" in res.output
    assert "queue reap failed: the broker went away" in res.output
    assert "gate reminders failed: the ledger went away" in res.output
    assert "gate timeouts failed: the gates went away" in res.output
    assert wired.notifier.waited


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_invalid_engine() -> None:
    res = runner.invoke(Main.app, ["worker", "--engines", "nonexistent"])
    assert res.exit_code == 2


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_invalid_provider() -> None:
    res = runner.invoke(Main.app, ["worker", "--provider", "nonexistent"])
    assert res.exit_code == 2
    assert "provider must be 'scripted', 'claudeloop', or 'gptossloop'" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_project_flag_selects_that_project(tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            older = await resources.projects.create(
                "older-proj", tmp_path / "older", max_cycles=1, config={}
            )
            await resources.projects.create(
                "newer-proj", tmp_path / "newer", max_cycles=1, config={}
            )
            return older.project_id

    older_id = asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--project", str(older_id)], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "project=older-proj" in res.output
    assert "no ready job" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_unknown_project_exits_1(tmp_path: Path) -> None:
    from uuid import uuid4

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("some-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--project", str(uuid4())], obj=wired.composition
    )
    assert wired.apps == 1 and wired.wakeup.opened == 0
    assert res.exit_code == 1
    assert "no projects found" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_engines_allow_list_with_claudeloop(tmp_path: Path) -> None:
    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("eng-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "claudeloop,codexloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_engines_allow_list_without_claudeloop(tmp_path: Path) -> None:
    """The implementer falls back to the first allowed engine when
    claudeloop isn't in the allow list."""

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("eng2-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "codexloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
def test_worker_refuses_an_allow_list_naming_a_retired_engine(retired: str) -> None:
    """ADR-0078 retired cursorloop and agyloop. A worker started with one in `--engines`
    is refused before anything is built, and the refusal names the decision."""
    res = runner.invoke(Main.app, ["worker", "--once", "--engines", f"claudeloop,{retired}"])
    assert res.exit_code == 2, res.output
    assert f"Invalid engine: '{retired}' is not a valid EngineId -- " in res.output
    assert "ADR-0078" in res.output
    assert "worker started" not in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_refuses_an_allow_list_that_matches_no_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--engines qwenloop` without the feature switch used to start a worker holding
    zero adapters, which then deferred every engine-driven job every five minutes,
    silently, forever. Nothing downstream can recover from that, so the allow-list has
    to be refused at startup -- with the reason and the switch that fixes it."""
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("no-engine-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "qwenloop"], obj=wired.composition
    )
    assert wired.apps == 1 and wired.wakeup.opened == 0
    assert res.exit_code == 2, res.output
    assert "matches none of this worker's engines" in res.output
    assert "claudeloop" in res.output
    assert "VIBEY_FEATURE_QWENLOOP=1" in res.output
    assert "worker started" not in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_sweeps_qwenloop_when_the_feature_is_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the feature on, qwenloop is an engine this worker really runs, so it has to
    be preflighted and warned about like every other one. It was the single engine the
    startup sweep could not see: the worker selected it while its health row stayed
    empty, so the operator depending on it had no way to learn it was ineligible."""
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "1")

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("standby-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "qwenloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no recorded conformance for qwenloop" in res.output
    assert "no ready job" in res.output

    async def check() -> tuple[str, ...]:
        async with BootstrapSupport.build_app() as resources:
            latest = await resources.projects.get_latest()
            assert latest is not None
            records = await resources.engine_health_service.list_for_project(latest.project_id)
            return tuple(sorted(r.engine_id.value for r in records))

    assert asyncio.run(check()) == ("qwenloop",)


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_sweeps_claudeloop_local_when_its_feature_is_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same resolver adds the second local engine to the pool the startup sweep
    preflights -- and, with no --provider, runs DESIGN/DECOMPOSE on the sovereign
    providers (8.a, #115 B5)."""
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    monkeypatch.setenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", "1")

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("local-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", "claudeloop-local"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no recorded conformance for claudeloop-local" in res.output
    assert "provider=claudeloop" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_defaults_to_the_sovereign_providers_from_the_project_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    monkeypatch.delenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", raising=False)

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create(
                "config-proj",
                tmp_path,
                max_cycles=1,
                config={"features": {"qwenloop": True}},
            )

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=claudeloop" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_an_explicit_provider_still_wins_over_the_sovereign_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "1")

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("explicit-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--provider", "scripted"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=scripted" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_with_no_local_engine_the_default_provider_is_gptossloop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_FEATURE_GPTOSSLOOP", "0")
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    monkeypatch.delenv("VIBEY_FEATURE_CLAUDELOOP_LOCAL", raising=False)

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("paid-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    # #322 (sub-doctrine 8.b): the sovereign pair is always on, so no switch is needed.
    assert res.exit_code == 0, res.output
    assert "provider=claudeloop" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_provider_claudeloop_constructs_live_providers(tmp_path: Path) -> None:
    """--provider claudeloop builds the live design provider without any
    subprocess spawn at construction time."""

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("live-prov-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(
        Main.app, ["worker", "--once", "--provider", "claudeloop"], obj=wired.composition
    )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=claudeloop" in res.output
    assert "no ready job" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_refuses_the_deleted_opencode_provider() -> None:
    """The OpenCode provider was deleted with its engine (sub-doctrine 8.b): naming it is
    refused like any other unknown provider, before anything is built."""
    res = runner.invoke(Main.app, ["worker", "--once", "--provider", "opencode"])
    assert res.exit_code == 2
    assert "provider must be 'scripted', 'claudeloop', or 'gptossloop'" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_provider_gptossloop_constructs_live_providers(tmp_path: Path) -> None:
    """--provider gptossloop (8.a's sovereign path) builds the live design provider
    without any network call at construction time, with no evidence dir configured."""

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("qwenloop-prov-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    from unittest.mock import patch

    wired = _ComposedWithFakeWakeup()
    with (
        patch.dict(os.environ, {}, clear=False),
    ):
        os.environ.pop("VIBEY_EVIDENCE_DIR", None)
        res = runner.invoke(
            Main.app, ["worker", "--once", "--provider", "gptossloop"], obj=wired.composition
        )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=gptossloop" in res.output
    assert "is now --provider" not in res.output
    assert "no ready job" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_provider_qwenloop_picks_up_evidence_dir(tmp_path: Path) -> None:
    """VIBEY_EVIDENCE_DIR is how the operator hands the sovereign research stage its
    reading; --provider qwenloop must actually read it rather than ignore it. `qwenloop`
    is the provider's old name, read as gptossloop and said so (ADR-0064)."""

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create(
                "qwenloop-evidence-proj", tmp_path, max_cycles=1, config={}
            )

    asyncio.run(seed())
    from unittest.mock import patch

    evidence_dir = tmp_path / "evidence"
    evidence_dir.mkdir()
    wired = _ComposedWithFakeWakeup()
    with (
        patch.dict(os.environ, {"VIBEY_EVIDENCE_DIR": str(evidence_dir)}),
    ):
        res = runner.invoke(
            Main.app, ["worker", "--once", "--provider", "qwenloop"], obj=wired.composition
        )
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "provider=gptossloop" in res.output
    assert "--provider qwenloop is now --provider gptossloop (ADR-0064)" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_parallelism_spawns_gathered_loops(tmp_path: Path) -> None:
    """-j 2 continuous takes the gathered branch and ends the way a pod does: SIGTERM
    while idle, both loops drain, exit 0. Not a KeyboardInterrupt from the mock --
    raised inside one of two tasks, it escapes the event loop mid-flight and left
    asyncio.run's shutdown waiting on the other loop past CI's timeout (#1255)."""
    import signal

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("par-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    async def sigterm(*_args: object, **_kwargs: object) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.sleep(0.1)

    wired = _ComposedWithFakeWakeup(sigterm)
    res = runner.invoke(Main.app, ["worker", "-j", "2"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "parallelism=2" in res.output
    assert "draining on SIGTERM" in res.output


# ── watch state_fetcher coverage ──────────────────────────────────────────────


def test_watch_state_fetcher_is_invoked(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock, patch

    pid = asyncio.run(_seed_status_project(tmp_path))
    fetcher_called = False

    with patch("vibey.tui.engine.services.vibey_dashboard_app.VibeyDashboardApp") as mock_app_cls:

        def capture_init(**kwargs: object) -> AsyncMock:
            fetcher = kwargs.get("state_fetcher")

            async def run_async_calls_fetcher() -> None:
                nonlocal fetcher_called
                if fetcher is not None:
                    await fetcher()
                    fetcher_called = True

            m = AsyncMock()
            m.run_async = run_async_calls_fetcher
            return m

        mock_app_cls.side_effect = capture_init
        res = runner.invoke(Main.app, ["watch", str(pid)])
        assert res.exit_code == 0, res.output
    assert fetcher_called


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_warns_about_engines_without_conformance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sweep records preflight but never grants conformance -- until
    doctor --conformance --record runs, engine-driven jobs can't select."""
    # The sweep covers the two paid engines plus gptossloop, the local engine on
    # by default: pin both switches so an ambient VIBEY_FEATURE_* cannot change
    # the swept set this count asserts on.
    monkeypatch.setenv("VIBEY_FEATURE_GPTOSSLOOP", "1")
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("sweep-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no recorded conformance" in res.output
    assert "doctor --conformance --record" in res.output
    assert "preflight feasibility: INFEASIBLE" in res.output
    assert "first repair: agent.availability" in res.output

    async def check() -> int:
        async with BootstrapSupport.build_app() as resources:
            latest = await resources.projects.get_latest()
            assert latest is not None
            records = await resources.engine_health_service.list_for_project(latest.project_id)
            assert all(r.installed for r in records)
            assert all(not r.conformance_ok for r in records)
            return len(records)

    # The two paid engines, and gptossloop, the local engine on by default (ADR-0064).
    assert asyncio.run(check()) == 3


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_stays_quiet_when_every_engine_has_conformance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    # Conformance is seeded for the swept set below (the defaults plus gptossloop),
    # so the opt-in qwenloop must stay off or its warning would rightly appear.
    monkeypatch.setenv("VIBEY_FEATURE_GPTOSSLOOP", "1")
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            project = await resources.projects.create(
                "quiet-sweep-proj", tmp_path, max_cycles=1, config={}
            )
            good = PreflightResult(installed=True, version="1.0.0", auth_ok=True)
            # Every engine this worker runs: the defaults, and gptossloop (ADR-0064).
            for engine_id in (*resources.engine_adapters, EngineId.GPTOSSLOOP):
                await resources.engine_health_service.update_from_preflight(
                    project.project_id, engine_id, good, conformance_ok=True
                )

    asyncio.run(seed())

    wired = _ComposedWithFakeWakeup()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1
    assert res.exit_code == 0, res.output
    assert "no recorded conformance" not in res.output
    assert "preflight feasibility: UNKNOWN" in res.output
    assert "no measured shortfall" in res.output


def test_doctor_record_persists_preflight_only(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("doc-rec-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=PreflightResult(installed=True, version="9.9.9", auth_ok=True)),
    ):
        res = runner.invoke(Main.app, ["doctor", "--record", "--engine", "claudeloop"])
    assert res.exit_code == 0, res.output
    assert "recorded preflight for claudeloop" in res.output

    async def check() -> None:
        async with BootstrapSupport.build_app() as resources:
            latest = await resources.projects.get_latest()
            assert latest is not None
            record = await resources.engine_health_repo.get(latest.project_id, "claudeloop")
            assert record is not None
            assert record.version == "9.9.9"
            assert record.conformance_ok is False

    asyncio.run(check())


@pytest.mark.parametrize("probe_returncode", [0, 2])
@pytest.mark.parametrize("probe_stderr", ["", "probe failed"])
def test_doctor_sovereign_fit_uses_the_current_interpreter_and_fixed_probe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    probe_returncode: int,
    probe_stderr: str,
) -> None:
    """The portable probe must run from this environment, not an arbitrary PATH python."""
    from unittest.mock import AsyncMock

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    seen: list[list[str]] = []

    def fake_run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.append(argv)
        code = probe_returncode if argv and argv[0] == sys.executable else 0
        return subprocess.CompletedProcess(argv, code, stdout="{}\n", stderr=probe_stderr)

    monkeypatch.setattr("vibey.cli.engine.controllers.main.subprocess.run", fake_run)
    output = tmp_path / "fit.json"
    with monkeypatch.context() as scoped:
        scoped.setattr(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            AsyncMock(return_value=PreflightResult(installed=False, version=None, auth_ok=False)),
        )
        result = runner.invoke(
            Main.app,
            ["doctor", "--sovereign-fit", "--fit-output", str(output), "--engine", "claudeloop"],
        )

    assert result.exit_code == 0, result.output
    assert seen
    probe_argv = seen[-1]
    assert probe_argv[0] == sys.executable
    assert probe_argv[-2] == "--record"
    assert probe_argv[-1] == str(output)
    assert probe_argv[1].endswith("scripts/sovereign_probe.py")
    expected = "sovereign fit PASS" if probe_returncode == 0 else "sovereign fit FAIL"
    assert expected in result.output


def test_doctor_record_with_conformance_grants_eligibility(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.conformance_check_result import ConformanceCheckResult
    from vibey.application.engine.contracts.conformance_report import ConformanceReport
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("doc-conf-proj", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    from vibey.domain.engine.models.engine_id import EngineId

    ok_report = ConformanceReport(
        engine_id=EngineId.CLAUDELOOP,
        checks=(ConformanceCheckResult(name="binary", ok=True),),
    )
    with (
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=AsyncMock(
                return_value=PreflightResult(installed=True, version="9.9.9", auth_ok=True)
            ),
        ),
        patch(
            "vibey.application.engine.services.conformance.Conformance.run_conformance",
            new=AsyncMock(return_value=ok_report),
        ),
    ):
        res = runner.invoke(
            Main.app, ["doctor", "--conformance", "--record", "--engine", "claudeloop"]
        )
    assert res.exit_code == 0, res.output
    assert "recorded engine_health for claudeloop" in res.output

    async def check() -> None:
        async with BootstrapSupport.build_app() as resources:
            latest = await resources.projects.get_latest()
            assert latest is not None
            record = await resources.engine_health_repo.get(latest.project_id, "claudeloop")
            assert record is not None
            assert record.conformance_ok is True

    asyncio.run(check())


def test_doctor_record_without_projects_exits_1() -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=PreflightResult(installed=True, version="1.0.0", auth_ok=True)),
    ):
        res = runner.invoke(Main.app, ["doctor", "--record", "--engine", "claudeloop"])
    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_doctor_record_specific_project(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            older = await resources.projects.create(
                "rec-older", tmp_path / "older", max_cycles=1, config={}
            )
            await resources.projects.create(
                "rec-newer", tmp_path / "newer", max_cycles=1, config={}
            )
            return older.project_id

    older_id = asyncio.run(seed())
    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=PreflightResult(installed=True, version="1.0.0", auth_ok=True)),
    ):
        res = runner.invoke(
            Main.app, ["doctor", "--record", "--engine", "claudeloop", "--project", str(older_id)]
        )
    assert res.exit_code == 0, res.output

    async def check() -> None:
        async with BootstrapSupport.build_app() as resources:
            record = await resources.engine_health_repo.get(older_id, "claudeloop")
            assert record is not None

    asyncio.run(check())


def test_worker_rejects_unknown_azure_mode() -> None:
    res = runner.invoke(Main.app, ["worker", "--azure", "gcp"])
    assert res.exit_code == 2
    assert "memory" in res.output and "az" in res.output


def test_worker_azure_az_requires_a_logged_in_cli(tmp_path: Path) -> None:
    _seed_cloud_project(tmp_path, {"deploy": {"target": "azure"}})
    wired = _CloudWorker({"az": CommandResult(1, "", "Please run 'az login' to setup account.")})

    res = runner.invoke(Main.app, ["worker", "--azure", "az", "--once"], obj=wired.composition)

    assert res.exit_code == 1, res.output
    assert "az login" in res.output
    assert wired.cli.calls == [AzCliClientAdapter.PREFLIGHT_ARGV]


def test_worker_azure_az_builds_the_real_adapter_when_logged_in(tmp_path: Path) -> None:
    _seed_cloud_project(tmp_path, {"deploy": {"target": "azure"}})
    wired = _CloudWorker({"az": CommandResult(0, "", "")})

    res = runner.invoke(Main.app, ["worker", "--azure", "az", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert "deploy_target=azure cloud=cli" in res.output
    assert wired.cli.calls == [AzCliClientAdapter.PREFLIGHT_ARGV]


def test_worker_without_wait_still_exits_when_no_project_exists() -> None:
    """The one-shot CLI default stays honest: nothing to work on is an
    error, not a hang."""
    res = runner.invoke(Main.app, ["worker"])

    assert res.exit_code == 1
    assert "no projects found" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_wait_for_project_polls_until_one_appears(tmp_path: Path) -> None:
    """A long-lived deployment must not exit when no project exists yet:
    exiting is a restart loop that ends only when a human creates one, and
    the crash counter makes a healthy worker look broken (observed on a
    real minikube install before this flag). The project is created from
    inside the sleep, exactly as it would be while a Deployment waits."""
    from unittest.mock import AsyncMock, patch

    async def create_project(_seconds: float) -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("late", tmp_path, max_cycles=1, config={})

    wired = _ComposedWithFakeWakeup()
    with (
        patch(
            "vibey.cli.engine.controllers.main.asyncio.sleep",
            new=AsyncMock(side_effect=create_project),
        ) as slept,
    ):
        res = runner.invoke(
            Main.app, ["worker", "--wait-for-project", "1", "--once"], obj=wired.composition
        )
    assert wired.wakeup.opened == wired.wakeup.closed == 1

    assert res.exit_code == 0, res.output
    assert "no project yet; polling every 1s" in res.output
    assert slept.await_count == 1


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_drains_on_sigterm_rather_than_claiming_more(tmp_path: Path) -> None:
    """Kubernetes scale-in is SIGTERM, a wait, then SIGKILL. Before this,
    the worker ignored SIGTERM entirely: measured on minikube, a pod kept
    processing jobs 77s after the signal and five 'terminated' pods still
    held live Postgres connections while the Deployment reported 0/0.
    Scale-to-zero freed nothing and the eventual SIGKILL would land
    mid-session. The signal arrives here exactly where a real scale-in
    delivers it -- while the worker sits idle waiting for the next job."""
    import signal

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("drain", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())

    async def sigterm(*_args: object, **_kwargs: object) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        # Let the loop's signal self-pipe deliver it before the next claim.
        await asyncio.sleep(0.1)

    wired = _ComposedWithFakeWakeup(sigterm)
    res = runner.invoke(Main.app, ["worker", "-j", "1"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1

    assert res.exit_code == 0, res.output
    assert "draining on SIGTERM" in res.output
    # The point of the flag: it stopped claiming. One idle wait, then out.
    assert wired.notifier.waited == 1


def test_doctor_cluster_passes_against_a_migrated_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The in-cluster preflight is a different question from engine health:
    it asks whether this deployment is wired correctly at all."""
    from unittest.mock import patch

    async def migrate() -> None:
        async with BootstrapSupport.build_app():
            pass

    asyncio.run(migrate())
    monkeypatch.chdir(tmp_path)
    for var in _ENGINE_KEY_VARS:
        monkeypatch.delenv(var, raising=False)

    # Every engine on PATH and no key: the default chart install on the image
    # since ADR-0037, which bundles every runner. Not a fault -- the worker was
    # never told to use an engine.
    with patch("shutil.which", side_effect=lambda binary: f"/app/.venv/bin/{binary}"):
        res = runner.invoke(Main.app, ["doctor", "--cluster"])

    assert res.exit_code == 0, res.output
    assert "PASS engine-auth" in res.output
    assert "PASS database" in res.output
    assert "PASS migrations" in res.output


# Every variable cluster_preflight.ENGINE_API_KEY_ENVS accepts, so a developer's
# own shell cannot decide these tests.
_ENGINE_KEY_VARS = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "OPENAI_API_KEY",
    "AZURE_OPENAI_API_KEY",
    "CODEX_API_KEY",
)


def test_doctor_cluster_holds_the_worker_to_its_engines_allow_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same install told `--engines claudeloop` with no key mounted is the
    misconfiguration this check exists for: Ready, and no BUILD job can run."""
    from unittest.mock import patch

    monkeypatch.chdir(tmp_path)
    for var in _ENGINE_KEY_VARS:
        monkeypatch.delenv(var, raising=False)

    with patch("shutil.which", side_effect=lambda binary: f"/app/.venv/bin/{binary}"):
        res = runner.invoke(
            Main.app, ["doctor", "--cluster", "--engines", "claudeloop", "--provider", "scripted"]
        )

    assert res.exit_code == 1
    assert "FAIL engine-auth" in res.output
    assert "installed but unauthenticated: claudeloop" in res.output


def test_doctor_cluster_refuses_a_worker_flag_the_worker_would_refuse() -> None:
    res = runner.invoke(Main.app, ["doctor", "--cluster", "--engines", "gpt"])

    assert res.exit_code == 2
    assert "Invalid worker flag" in res.output


@pytest.mark.parametrize("flag", [["--engines", "claudeloop"], ["--provider", "scripted"]])
def test_doctor_worker_flags_without_cluster_are_refused_not_ignored(flag: list[str]) -> None:
    """Silently dropping them would read as a check that ran."""
    res = runner.invoke(Main.app, ["doctor", *flag])

    assert res.exit_code == 2
    assert "apply only with --cluster" in res.output


def test_doctor_cluster_exits_nonzero_when_the_database_is_unreachable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A preflight that reported success against a database nobody reached
    would be worse than no preflight."""
    from unittest.mock import patch

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://nobody@127.0.0.1:1/nothing")

    with patch("shutil.which", return_value=None):
        res = runner.invoke(Main.app, ["doctor", "--cluster"])

    assert res.exit_code == 1
    assert "FAIL database" in res.output


def test_operator_command_runs_the_operator_scoped_to_a_namespace() -> None:
    from unittest.mock import patch

    with patch("vibey.infrastructure.engine.controllers.handlers.Handlers.run") as run_operator:
        res = runner.invoke(Main.app, ["operator", "--namespace", "vibey"])

    assert res.exit_code == 0, res.output
    run_operator.assert_called_once_with(namespace="vibey")


def test_operator_command_explains_itself_when_the_extra_is_not_installed() -> None:
    """kopf is an optional extra, so the failure mode has to name the fix
    rather than surfacing a raw ImportError traceback."""
    import sys
    from unittest.mock import patch

    with patch.dict(sys.modules, {"vibey.infrastructure.engine.controllers.handlers": None}):
        res = runner.invoke(Main.app, ["operator"])

    assert res.exit_code == 1
    assert "vibey-engine[operator]" in res.output


async def test_recorded_spend_is_visible_to_the_budget_brake(tmp_path: Path) -> None:
    """The bug this guards: DESIGN spend reached no ledger, so
    LedgerBudgetSource summed zero for the phase and the project's cap --
    however large or small -- could never trip. Measured live before the
    fix: 83 QuestionAsked events across eight projects and not one
    TurnCompleted or BudgetSpent, while a single design turn had cost
    $0.44.
    """
    from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
    from vibey.cli.engine.controllers.main import Main
    from vibey.domain.engine.models.phase import Phase

    async with BootstrapSupport.build_app() as resources:
        project = await resources.projects.create("brake", tmp_path, max_cycles=1, config={})
        record = Main._build_spend_recorder(
            resources.ledger,
            project.project_id,
            project.cycle,
            Phase.DESIGN,
            engine_id=EngineId.CLAUDELOOP,
        )
        await record(2, 0.6916597)

        source = LedgerBudgetSource(resources.ledger, max_dollars=200.0)
        ledger = await source.current(project.project_id, project.cycle)

    assert ledger.turns_spent == 2
    assert ledger.dollars_spent == pytest.approx(0.6916597)


def test_recover_no_args() -> None:
    result = runner.invoke(Main.app, ["recover"])
    assert result.exit_code == 1
    assert "Must specify either --project <id> or --all" in result.stdout


def test_recover_all_projects(tmp_path: Path) -> None:
    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            _ = resources

    asyncio.run(seed())

    result = runner.invoke(Main.app, ["recover", "--all"])
    assert result.exit_code == 0
    assert "Recovered 0 stuck job(s)." in result.stdout


def test_recover_counts_the_jobs_it_put_back(tmp_path: Path) -> None:
    """The bug this guards: the count came from a pattern written
    r"UPDATE (\\d+)" -- a doubled backslash, so it looked for a literal
    backslash and never matched asyncpg's "UPDATE 1" status tag. Every
    recovery, however many rows it reset, reported `Recovered 0 stuck job(s).`
    """

    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            project = await resources.projects.create(
                "recover-count", tmp_path, max_cycles=1, config={}
            )
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(
                        project.project_id, project.cycle, "test.work", "1"
                    ),
                    requirement={},
                )
            )
            # A worker that crashed mid-job leaves exactly this behind: a job
            # in `leased`, with a lease nobody will ever heartbeat again.
            leased = await resources.jobs.claim(
                project.project_id, owner="crashed-worker", lease=timedelta(minutes=5)
            )
            assert leased is not None
            return project.project_id

    project_id = asyncio.run(seed())

    result = runner.invoke(Main.app, ["recover", "--project", str(project_id)])
    assert result.exit_code == 0
    assert "Recovered 1 stuck job(s)." in result.stdout


def _project_with_a_leased_job(tmp_path: Path, name: str) -> UUID:
    """What a crashed worker leaves behind: a job in `leased` that nothing will heartbeat."""

    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            project = await resources.projects.create(name, tmp_path, max_cycles=1, config={})
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(
                        project.project_id, project.cycle, "test.work", "1"
                    ),
                    requirement={},
                )
            )
            leased = await resources.jobs.claim(
                project.project_id, owner="crashed-worker", lease=timedelta(minutes=5)
            )
            assert leased is not None
            return project.project_id

    return asyncio.run(seed())


class _FakeWorkerStopper:
    def __init__(self, *, survivors: tuple[int, ...] = (), workers: bool = True) -> None:
        from vibey.infrastructure.engine.models.process_info import ProcessInfo
        from vibey.infrastructure.engine.models.stop_plan import StopPlan
        from vibey.infrastructure.engine.models.stop_report import StopReport

        row = ProcessInfo(pid=4242, ppid=1, uid=501, state="S", argv=("vibey", "worker"))
        self._plan = StopPlan((row,) if workers else (), ())
        self._report = StopReport(
            terminated=() if survivors else (4242,), killed=(), survivors=survivors
        )
        self.stopped = False

    def plan(self, project_id=None, *, include_shared=False):  # type: ignore[no-untyped-def]
        return self._plan

    def stop(self, plan, *, grace_seconds):  # type: ignore[no-untyped-def]
        self.stopped = True
        return self._report


def test_recover_dry_run_counts_the_leased_jobs_and_changes_nothing(tmp_path: Path) -> None:
    project_id = _project_with_a_leased_job(tmp_path, "recover-dry")

    dry = runner.invoke(Main.app, ["recover", "--project", str(project_id), "--dry-run"])
    assert dry.exit_code == 0, dry.output
    assert "would recover 1 stuck job(s)" in dry.output

    everyone = runner.invoke(Main.app, ["recover", "--all", "--dry-run"])
    assert everyone.exit_code == 0 and "would recover" in everyone.output

    real = runner.invoke(Main.app, ["recover", "--project", str(project_id)])
    assert "Recovered 1 stuck job(s)." in real.output  # the dry runs left it leased


def test_recover_stop_workers_stops_them_first_and_then_resets_the_leases(
    tmp_path: Path,
) -> None:
    from unittest.mock import MagicMock, patch

    project_id = _project_with_a_leased_job(tmp_path, "recover-stop")
    stopper = _FakeWorkerStopper()

    with patch(
        "vibey.cli.engine.controllers.main.WorkerStopper",
        new=MagicMock(return_value=stopper),
    ):
        result = runner.invoke(
            Main.app, ["recover", "--project", str(project_id), "--stop-workers", "--grace", "3"]
        )

    assert result.exit_code == 0, result.output
    assert stopper.stopped
    assert "stopping these processes:" in result.output and "worker 4242" in result.output
    assert "Recovered 1 stuck job(s)." in result.output


def test_recover_stop_workers_refuses_to_reset_while_a_worker_survives(tmp_path: Path) -> None:
    from unittest.mock import MagicMock, patch

    project_id = _project_with_a_leased_job(tmp_path, "recover-survivor")
    stopper = _FakeWorkerStopper(survivors=(4242,))

    with patch(
        "vibey.cli.engine.controllers.main.WorkerStopper",
        new=MagicMock(return_value=stopper),
    ):
        refused = runner.invoke(
            Main.app, ["recover", "--project", str(project_id), "--stop-workers"]
        )

    assert refused.exit_code == 1
    assert "still running after SIGKILL: 4242" in refused.output
    assert "Recovered" not in refused.output
    again = runner.invoke(Main.app, ["recover", "--project", str(project_id)])
    assert "Recovered 1 stuck job(s)." in again.output  # nothing was reset


def test_recover_stop_workers_dry_run_lists_the_workers_and_signals_none(tmp_path: Path) -> None:
    from unittest.mock import MagicMock, patch

    project_id = _project_with_a_leased_job(tmp_path, "recover-stop-dry")
    stopper = _FakeWorkerStopper()

    with patch(
        "vibey.cli.engine.controllers.main.WorkerStopper",
        new=MagicMock(return_value=stopper),
    ):
        result = runner.invoke(
            Main.app, ["recover", "--project", str(project_id), "--stop-workers", "--dry-run"]
        )

    assert result.exit_code == 0, result.output
    assert "would stop these processes:" in result.output and not stopper.stopped
    assert "would recover 1 stuck job(s)" in result.output


def test_recover_with_project(tmp_path: Path) -> None:
    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            _ = resources

    asyncio.run(seed())

    import uuid

    pid = str(uuid.uuid4())
    result = runner.invoke(Main.app, ["recover", "--project", pid])
    assert result.exit_code == 0
    assert "Recovered 0 stuck job(s)." in result.stdout


# ── a project's declared engine environment reaches the probes ────────────────
#
# `engine_environment` in the project record is how a project hands an engine the
# credential its own configuration reads -- a relay's provider key, a service-account
# file for a vendor's cloud lane. `build_full_worker` applied it, but the startup preflight sweep and
# `vibey doctor --conformance --record --project X` still probed with the DEFAULT
# policy, so the auth check and the conformance run could not see the credential the
# real session would get: the engine read "auth FAIL" and never became eligible.

_DECLARED_CREDENTIALS = [
    (EngineId.CODEXLOOP, "OPENROUTER_API_KEY"),
    (EngineId.CLAUDELOOP, "GOOGLE_APPLICATION_CREDENTIALS"),
]


def _probe_recorder(seen: dict[str, dict[str, str]]):  # type: ignore[no-untyped-def]
    """A stand-in `LoopProcessAdapter.preflight` that records the environment the real
    `--version`/`doctor` probes would have been started with."""
    from vibey.application.engine.contracts.preflight_result import PreflightResult

    async def preflight(self):  # type: ignore[no-untyped-def]
        seen[self.descriptor.engine_id.value] = self._engine_environment()
        return PreflightResult(installed=True, version="1.0.0", auth_ok=True)

    return preflight


@pytest.mark.parametrize(("engine", "credential"), _DECLARED_CREDENTIALS)
def test_the_startup_preflight_probes_with_the_projects_declared_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, engine: EngineId, credential: str
) -> None:
    from unittest.mock import patch

    monkeypatch.setenv(credential, "declared-secret")

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create(
                "declared-env-proj",
                tmp_path,
                max_cycles=1,
                config={"engine_environment": {"engines": {engine.value: [credential]}}},
            )

    asyncio.run(seed())
    seen: dict[str, dict[str, str]] = {}
    wired = _ComposedWithFakeWakeup()
    with (
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=_probe_recorder(seen),
        ),
    ):
        res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)
    assert wired.wakeup.opened == wired.wakeup.closed == 1

    assert res.exit_code == 0, res.output
    assert seen[engine.value].get(credential) == "declared-secret"
    assert "VIBEY_PG_URL" not in seen[engine.value]
    # Declared for one engine, it reaches that engine only.
    others = [e for e in seen if e != engine.value]
    assert others and all(credential not in seen[e] for e in others)


@pytest.mark.parametrize(("engine", "credential"), _DECLARED_CREDENTIALS)
def test_doctor_record_probes_and_conforms_with_the_target_projects_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, engine: EngineId, credential: str
) -> None:
    from unittest.mock import patch

    from vibey.application.engine.contracts.conformance_check_result import ConformanceCheckResult
    from vibey.application.engine.contracts.conformance_report import ConformanceReport

    monkeypatch.setenv(credential, "declared-secret")

    async def seed() -> UUID:
        async with BootstrapSupport.build_app() as resources:
            project = await resources.projects.create(
                "doctor-env-proj",
                tmp_path,
                max_cycles=1,
                config={"engine_environment": {"engines": {engine.value: [credential]}}},
            )
            # A newer project without the declaration: --project must pick the older.
            await resources.projects.create("other-proj", tmp_path / "o", max_cycles=1, config={})
            return project.project_id

    project_id = asyncio.run(seed())
    probed: dict[str, dict[str, str]] = {}
    conformed: dict[str, dict[str, str]] = {}

    async def conformance(adapter, **kwargs):  # type: ignore[no-untyped-def]
        conformed[adapter.descriptor.engine_id.value] = adapter._engine_environment()
        return ConformanceReport(
            engine_id=adapter.descriptor.engine_id,
            checks=(ConformanceCheckResult(name="binary", ok=True),),
        )

    with (
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=_probe_recorder(probed),
        ),
        patch(
            "vibey.application.engine.services.conformance.Conformance.run_conformance",
            new=conformance,
        ),
    ):
        res = runner.invoke(
            Main.app,
            [
                "doctor",
                "--conformance",
                "--record",
                "--engine",
                engine.value,
                "--project",
                str(project_id),
            ],
        )

    assert res.exit_code == 0, res.output
    assert probed[engine.value].get(credential) == "declared-secret"
    assert conformed[engine.value].get(credential) == "declared-secret"
    assert "VIBEY_PG_URL" not in probed[engine.value]


def test_doctor_without_record_probes_with_the_default_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No --record, no target project: nothing declares anything, so nothing extra."""
    from unittest.mock import patch

    monkeypatch.setenv("OPENROUTER_API_KEY", "undeclared-secret")
    probed: dict[str, dict[str, str]] = {}
    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=_probe_recorder(probed),
    ):
        res = runner.invoke(Main.app, ["doctor", "--engine", "codexloop"])

    assert res.exit_code == 0, res.output
    assert "OPENROUTER_API_KEY" not in probed["codexloop"]


def test_doctor_record_refuses_a_project_whose_engine_environment_is_forbidden(
    tmp_path: Path,
) -> None:
    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create(
                "forbidden-env-proj",
                tmp_path,
                max_cycles=1,
                config={"engine_environment": {"allow": ["VIBEY_PG_URL"]}},
            )

    asyncio.run(seed())
    res = runner.invoke(Main.app, ["doctor", "--record", "--engine", "codexloop"])

    assert res.exit_code != 0
    assert "VIBEY_PG_URL" in res.output


# ── doctor: is the app database reachable with no password at all? ──────────────


def test_doctor_fails_when_the_app_database_admits_a_passwordless_login(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult
    from vibey.infrastructure.engine.models.passwordless_reach_finding import (
        PasswordlessReachFinding,
    )
    from vibey.infrastructure.engine.models.reach_verdict import ReachVerdict

    seen: list[str] = []

    async def probe(self, dsn):  # type: ignore[no-untyped-def]
        seen.append(dsn)
        return PasswordlessReachFinding(ReachVerdict.FAIL, "accepts a password-less login")

    with (
        patch(
            "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
            new=AsyncMock(return_value=PreflightResult(installed=True, version="1", auth_ok=True)),
        ),
        patch(
            "vibey.infrastructure.engine.repositories.passwordless_reach_probe.PasswordlessReachProbe.probe",
            probe,
        ),
    ):
        res = runner.invoke(Main.app, ["doctor", "--engine", "claudeloop"])

    # A failure, not a warning: scram-sha-256 is the only way in (sub-doctrine 10.j).
    assert res.exit_code == 1, res.output
    assert "FAIL db-passwordless" in res.output
    assert "accepts a password-less login" in res.output
    assert seen == [os.environ["VIBEY_PG_URL"]]


def test_doctor_says_it_could_not_check_without_a_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import AsyncMock, patch

    from vibey.application.engine.contracts.preflight_result import PreflightResult

    monkeypatch.delenv("VIBEY_PG_URL", raising=False)
    with patch(
        "vibey.infrastructure.engine.services.loop_process_adapter.LoopProcessAdapter.preflight",
        new=AsyncMock(return_value=PreflightResult(installed=True, version="1", auth_ok=True)),
    ):
        res = runner.invoke(Main.app, ["doctor", "--engine", "claudeloop"])

    assert res.exit_code == 0, res.output
    assert "UNKNOWN db-passwordless" in res.output
    assert "VIBEY_PG_URL is not set" in res.output


def test_worker_auto_accept_design_refuses_to_serve_every_project() -> None:
    res = runner.invoke(Main.app, ["worker", "--auto-accept-design", "--all-projects"])
    assert res.exit_code == 2
    assert "use --project, not --all-projects" in res.output


def test_worker_accept_spec_json_needs_the_flag_it_belongs_to(tmp_path: Path) -> None:
    res = runner.invoke(Main.app, ["worker", "--accept-spec-json", str(tmp_path / "spec.json")])
    assert res.exit_code == 2
    assert "belongs to --auto-accept-design" in res.output


def test_worker_auto_accept_design_refuses_a_spec_file_it_cannot_read(tmp_path: Path) -> None:
    broken = tmp_path / "spec.json"
    broken.write_text("{not json")
    missing = tmp_path / "nowhere.json"

    for path in (broken, missing):
        res = runner.invoke(
            Main.app, ["worker", "--auto-accept-design", "--accept-spec-json", str(path)]
        )
        assert res.exit_code == 2
        assert f"--accept-spec-json {path}: cannot be read as a spec" in res.output


def _run_worker_with_auto_accept(tmp_path: Path, sweep: AsyncMock, *args: str) -> Result:
    from unittest.mock import patch

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("auto-accept", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(_interrupted)
    with (
        patch(
            "vibey.application.engine.services.design_auto_accept.DesignAutoAccept.run", new=sweep
        ),
    ):
        result = runner.invoke(
            Main.app, ["worker", "--auto-accept-design", *args], obj=wired.composition
        )
        assert wired.wakeup.opened == wired.wakeup.closed == 1
        return result


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_auto_accept_design_says_what_it_will_do_and_what_it_did(tmp_path: Path) -> None:
    from vibey.application.engine.contracts.design_auto_accept_report import DesignAutoAcceptReport

    sweep = AsyncMock(
        return_value=DesignAutoAcceptReport(
            project_id=None, accepted=True, message="accepted the design; entered build"
        )
    )

    res = _run_worker_with_auto_accept(tmp_path, sweep)

    assert "auto-accept-design: on, accepting the synthesized spec" in res.output
    assert "auto-accept-design: accepted the design; entered build" in res.output
    sweep.assert_awaited()


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_auto_accept_design_imports_the_named_spec_and_survives_a_failed_sweep(
    tmp_path: Path,
) -> None:
    spec_file = tmp_path / "reviewed.json"
    spec_file.write_text(
        json.dumps(
            {
                "objective": "Ship",
                "walking_skeleton": "one path",
                "criteria": [
                    {
                        "criterion_id": "C1",
                        "given": "g",
                        "when": "w",
                        "then": "t",
                        "fit": "f",
                    }
                ],
            }
        )
    )
    sweep = AsyncMock(side_effect=RuntimeError("the database went away"))

    res = _run_worker_with_auto_accept(tmp_path, sweep, "--accept-spec-json", str(spec_file))

    assert f"importing {spec_file} first" in res.output
    assert "design auto-accept failed: the database went away" in res.output


def test_worker_acceptance_flags_refuse_to_serve_every_project() -> None:
    for flag in (
        "--auto-accept-review",
        "--auto-finish-local",
        "--auto-accept-all",
        "--auto-publish",
    ):
        res = runner.invoke(Main.app, ["worker", flag, "--all-projects"])
        assert res.exit_code == 2, flag
        assert "use --project, not --all-projects" in res.output


def test_worker_auto_accept_all_takes_the_reviewed_spec_file_a_lone_flag_cannot() -> None:
    res = runner.invoke(
        Main.app, ["worker", "--auto-accept-review", "--accept-spec-json", "x.json"]
    )
    assert res.exit_code == 2
    assert "belongs to --auto-accept-design" in res.output


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_worker_says_which_acceptances_it_will_give(tmp_path: Path) -> None:
    from vibey.application.engine.contracts.gate_auto_answer_report import GateAutoAnswerReport

    sweep = AsyncMock(return_value=GateAutoAnswerReport(project_id=None))

    res = _run_worker_with_acceptances(tmp_path, sweep, "--auto-accept-all")

    assert (
        "REVIEW approvals (accept), the deployment choice (local_only, never deploy)" in res.output
    )
    assert "auto-accept-design: on, accepting the synthesized spec" in res.output
    assert "spending gates and every deployment gate still wait for you" in res.output
    sweep.assert_awaited()


def _run_worker_with_acceptances(tmp_path: Path, sweep: AsyncMock, *args: str) -> Result:
    from unittest.mock import patch

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("acceptances", tmp_path, max_cycles=1, config={})

    asyncio.run(seed())
    wired = _ComposedWithFakeWakeup(_interrupted)
    with (
        patch(
            "vibey.application.engine.services.gate_auto_answer_sweep.GateAutoAnswerSweep.run",
            new=sweep,
        ),
        patch(
            "vibey.application.engine.services.design_auto_accept.DesignAutoAccept.run",
            new=AsyncMock(),
        ),
    ):
        result = runner.invoke(Main.app, ["worker", *args], obj=wired.composition)
        assert wired.wakeup.opened == wired.wakeup.closed == 1
        return result


class _NothingToSweep:
    """The startup sweep with nothing to report: these tests are about the cloud client."""

    async def run(
        self, *, project_id: UUID, adapters: Mapping[EngineId, EngineAdapterInterface]
    ) -> StartupPreflightReport:
        return StartupPreflightReport(
            ineligible_engines=(),
            feasibility=FeasibilityAssessment(
                status="feasible",
                blocked_at=None,
                first_repair=None,
                confidence=1.0,
                required=0,
                required_measured=0,
            ),
        )


class _CloudWorker(_ComposedWithFakeWakeup):
    """The fake wakeup, a sweep with nothing to probe, and a scripted cloud CLI."""

    def __init__(self, answers: Mapping[str, CommandResult | BaseException] | None = None) -> None:
        super().__init__()
        self.cli = ScriptedCloudCli(answers)
        self.composition = CliComposition(
            open_app=self.open_app, cloud_clients=CloudClientSelector(executor=self.cli)
        )

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with super().open_app() as resources:
            yield dataclasses.replace(resources, conductor_preflight=_NothingToSweep())


def _seed_cloud_project(
    tmp_path: Path, config: dict[str, object], *, name: str = "cloud-proj"
) -> None:
    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create(name, tmp_path, max_cycles=1, config=config)

    asyncio.run(seed())


@pytest.mark.parametrize(
    ("argv", "said"),
    [
        (["--cloud", "gcp"], "--cloud must be 'memory' or 'cli'"),
        (["--cloud", "cli", "--azure", "az"], "pass only --cloud"),
    ],
)
def test_worker_refuses_bad_cloud_flags(argv: list[str], said: str) -> None:
    res = runner.invoke(Main.app, ["worker", *argv])

    assert res.exit_code == 2, res.output
    assert said in res.output


def test_worker_help_offers_cloud_and_hides_the_azure_alias() -> None:
    res = runner.invoke(Main.app, ["worker", "--help"], env={"COLUMNS": "200"})

    assert res.exit_code == 0
    assert "--cloud" in res.output
    assert "--azure" not in res.output


def test_worker_azure_az_refuses_a_project_targeting_openstack(tmp_path: Path) -> None:
    _seed_cloud_project(tmp_path, {})
    wired = _CloudWorker()

    res = runner.invoke(Main.app, ["worker", "--azure", "az", "--once"], obj=wired.composition)

    assert res.exit_code == 2, res.output
    assert 'target = "azure"' in res.output and "'openstack'" in res.output
    assert wired.cli.calls == []


def test_worker_cloud_cli_preflights_openstack_for_the_default_target(tmp_path: Path) -> None:
    _seed_cloud_project(tmp_path, {})
    wired = _CloudWorker({"openstack": CommandResult(0, "proj-1\n", "")})

    res = runner.invoke(Main.app, ["worker", "--cloud", "cli", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert "deploy_target=openstack cloud=cli" in res.output
    assert wired.cli.calls == [OpenStackCliAdapter.PREFLIGHT_ARGV]


@pytest.mark.parametrize(
    "answer",
    [
        CommandResult(1, "", "Missing value auth-url"),
        FileNotFoundError(2, "No such file or directory", "openstack"),
    ],
    ids=["no-credentials", "no-cli"],
)
def test_worker_cloud_cli_refuses_an_openstack_it_cannot_reach(
    tmp_path: Path, answer: CommandResult | BaseException
) -> None:
    _seed_cloud_project(tmp_path, {})
    wired = _CloudWorker({"openstack": answer})

    res = runner.invoke(Main.app, ["worker", "--cloud", "cli", "--once"], obj=wired.composition)

    assert res.exit_code == 1, res.output
    assert "--cloud cli with [deploy].target = 'openstack' requires OpenStack" in res.output


@pytest.mark.parametrize(
    ("stored", "target"),
    [({}, "azure"), ({"deploy": {"target": "openstack"}}, "openstack")],
    ids=["repository-answers", "stored-wins"],
)
def test_worker_takes_the_stored_deploy_table_over_the_repositorys(
    tmp_path: Path, stored: dict[str, object], target: str
) -> None:
    (tmp_path / "vibey.toml").write_text('[deploy]\ntarget = "azure"\n', encoding="utf-8")
    _seed_cloud_project(tmp_path, stored)
    wired = _CloudWorker()

    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert f"deploy_target={target} cloud=memory" in res.output
    assert wired.cli.calls == []


def test_worker_refuses_an_invalid_deploy_declaration(tmp_path: Path) -> None:
    (tmp_path / "vibey.toml").write_text('[deploy]\ntarget = "aws"\n', encoding="utf-8")
    _seed_cloud_project(tmp_path, {})

    res = runner.invoke(Main.app, ["worker", "--once"], obj=_CloudWorker().composition)

    assert res.exit_code == 3, res.output
    assert "deploy.target" in res.output


@pytest.mark.parametrize("flag", [["--cloud", "cli"], ["--azure", "az"]], ids=["cloud", "azure"])
def test_all_projects_picks_each_projects_cloud_and_refuses_only_the_one_it_cannot(
    tmp_path: Path, flag: list[str]
) -> None:
    refused_target = "azure" if flag[0] == "--cloud" else "openstack"

    async def seed() -> None:
        async with BootstrapSupport.build_app() as resources:
            project = await resources.projects.create(
                "stuck", tmp_path, max_cycles=1, config={"deploy": {"target": refused_target}}
            )
            await resources.jobs.enqueue(
                EnqueueRequest(
                    project_id=project.project_id,
                    cycle=project.cycle,
                    phase=Phase.INTAKE,
                    kind="test.work",
                    idempotency_key=Job.idempotency_key(project.project_id, 1, "t", "stuck"),
                    requirement={},
                )
            )

    asyncio.run(seed())
    wired = _CloudWorker({"az": CommandResult(1, "", "Please run 'az login'")})

    res = runner.invoke(
        Main.app, ["worker", "--all-projects", "--once", *flag], obj=wired.composition
    )

    assert res.exit_code == 0, res.output
    assert "project stuck refused: its jobs stay queued" in res.output
    assert "no ready job" in res.output


class _ComposedWithoutMeasurements(_ComposedWithFakeWakeup):
    """Resources built with no measurement port, as a bare `AppResources` is."""

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with BootstrapSupport.build_app() as resources:
            yield dataclasses.replace(resources, wakeup=self.wakeup, measurements=None)


@pytest.mark.usefixtures("_fast_engine_preflight")
def test_a_worker_with_no_measurement_port_starts_no_ticker(tmp_path: Path) -> None:
    async def seed_empty() -> None:
        async with BootstrapSupport.build_app() as resources:
            await resources.projects.create("unmeasured", tmp_path, max_cycles=1, config={})

    asyncio.run(seed_empty())

    wired = _ComposedWithoutMeasurements()
    res = runner.invoke(Main.app, ["worker", "--once"], obj=wired.composition)

    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


async def test_the_local_models_transport_is_measured_only_with_a_port() -> None:
    async with BootstrapSupport.build_app() as resources:
        measured = Main._ollama_transport(resources)
        plain = Main._ollama_transport(dataclasses.replace(resources, measurements=None))

    assert isinstance(measured, MeasuringOllamaTransport)
    assert isinstance(plain, UrllibOllamaTransport)


def test_status_names_its_object_source_and_cutoff(tmp_path: Path) -> None:
    """10.f: the text says what the status is about, where it was read, and when."""
    project_id = asyncio.run(_seed_status_project(tmp_path))

    res = runner.invoke(Main.app, ["status", str(project_id)])

    assert res.exit_code == 0, res.output
    lines = res.stdout.splitlines()
    status = lines[next(i for i, line in enumerate(lines) if line.startswith("Repo: ")) + 1]
    assert status.startswith(
        f"Status: project {project_id}: active (ready 1, leased 0) — scope: cycle 1; "
        "source: store-snapshot (project, job and engine_health rows; ledger"
    ), status
    assert datetime.fromisoformat(status.split("; cutoff: ")[1]).utcoffset() is not None


def test_status_json_carries_the_evidence_claim(tmp_path: Path) -> None:
    project_id = asyncio.run(_seed_status_project(tmp_path))

    before = datetime.now(UTC)
    res = runner.invoke(Main.app, ["status", "--json", str(project_id)])
    after = datetime.now(UTC)

    assert res.exit_code == 0, res.output
    (claim,) = json.loads(res.stdout)["evidence"]
    assert set(claim) == {
        "subject",
        "status",
        "detail",
        "source",
        "locator",
        "scope",
        "cutoff",
    }
    assert claim["status"] == "active"
    assert claim["source"] == "store-snapshot"
    assert claim["scope"] == "cycle 1"
    assert before <= datetime.fromisoformat(claim["cutoff"]) <= after


def test_worker_reads_paidloop_in_the_allow_list_as_its_default_adapter() -> None:
    """`--azure bogus` makes `worker` exit 2 after the allow-list is read and before it
    connects to anything."""
    res = runner.invoke(Main.app, ["worker", "--engines", "paidloop", "--azure", "bogus"])

    assert res.exit_code == 2, res.output
    assert "Invalid engine" not in res.output
    assert "--azure must be 'memory' or 'az'" in res.output
