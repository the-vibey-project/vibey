# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The work-once, deploy, doctor and install command tests that run on the in-memory app (#428).

Moved from the old operational command tests; no PostgreSQL."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from tests.fakes.cli import (
    FakePostgresLocalService,
    RecordingTuiApp,
)
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.postgres_status import PostgresStatus

# Typer force-enables rich ANSI styling whenever GITHUB_ACTIONS is set
# (typer/rich_utils.py), which CI always has and a local shell never does.
# That embeds escape codes inside option names, breaking plain substring
# checks against --help output -- disable it the way Typer itself exposes.
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})


@pytest.fixture
def app() -> InMemoryApp:
    return InMemoryApp()


async def _seed_status_project(app: InMemoryApp, tmp_path: Path) -> UUID:
    async with app.open_app() as resources:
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


async def _seed_ledger_project(app: InMemoryApp, tmp_path: Path) -> UUID:
    async with app.open_app() as resources:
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


def test_work_once_unknown_provider(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("prov-test", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(
        Main.app, ["work", str(pid), "--provider", "nonexistent"], obj=app.composition()
    )
    assert res.exit_code != 0


def test_work_once_visual_phase_rejects_an_unknown_provider(
    app: InMemoryApp, tmp_path: Path
) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("vis-test", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.VISUAL_DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(
        Main.app, ["work", str(pid), "--provider", "nonexistent"], obj=app.composition()
    )
    assert res.exit_code == 3, res.output
    assert "provider must be 'scripted', 'claudeloop', or 'gptossloop'" in res.output


def test_work_once_claudeloop_provider(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("cl-test", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(
        Main.app, ["work", str(pid), "--provider", "claudeloop"], obj=app.composition()
    )
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_work_once_qwenloop_provider(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--provider qwenloop (8.a's sovereign path) on the one-shot `work` command, with
    no VIBEY_EVIDENCE_DIR set — mirrors test_work_once_claudeloop_provider."""

    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create(
                "qwenloop-work-test", tmp_path, max_cycles=1, config={}
            )
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    monkeypatch.delenv("VIBEY_EVIDENCE_DIR", raising=False)
    res = runner.invoke(
        Main.app, ["work", str(pid), "--provider", "qwenloop"], obj=app.composition()
    )
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_work_once_qwenloop_provider_picks_up_evidence_dir(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create(
                "qwenloop-work-evidence", tmp_path, max_cycles=1, config={}
            )
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    evidence_dir = tmp_path / "evidence"
    evidence_dir.mkdir()
    monkeypatch.setenv("VIBEY_EVIDENCE_DIR", str(evidence_dir))
    res = runner.invoke(
        Main.app, ["work", str(pid), "--provider", "qwenloop"], obj=app.composition()
    )
    assert res.exit_code == 0, res.output
    assert "no ready job" in res.output


def test_enqueue_design_unknown_project(app: InMemoryApp) -> None:

    res = runner.invoke(Main.app, ["design", "resume", str(uuid4())], obj=app.composition())
    assert res.exit_code != 0


def test_enqueue_design_wrong_phase(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("phase-test", tmp_path, max_cycles=1, config={})
            await resources.projects.transition(p.project_id, expected=Phase.INTAKE, to=Phase.BUILD)
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["design", "resume", str(pid)], obj=app.composition())
    assert res.exit_code != 0


def test_accept_design_unknown_project(app: InMemoryApp) -> None:

    res = runner.invoke(Main.app, ["design", "accept", str(uuid4())], obj=app.composition())
    assert res.exit_code != 0


def test_accept_design_with_spec_json(app: InMemoryApp, tmp_path: Path) -> None:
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
        async with app.open_app() as resources:
            p = await resources.projects.create(
                "spec-accept", tmp_path / "repo", max_cycles=1, config={}
            )
            await resources.projects.transition(
                p.project_id, expected=Phase.INTAKE, to=Phase.DESIGN
            )
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(
        Main.app,
        ["design", "accept", str(pid), "--spec-json", str(spec_json)],
        obj=app.composition(),
    )
    assert res.exit_code == 0, res.output
    assert "accepted design" in res.output


def test_watch_with_replay(app: InMemoryApp, tmp_path: Path) -> None:
    pid = asyncio.run(_seed_ledger_project(app, tmp_path))
    screen = RecordingTuiApp()

    res = runner.invoke(
        Main.app,
        ["watch", str(pid), "--replay"],
        obj=app.composition(on_a_terminal=lambda: True, replay_app=screen),
    )

    assert res.exit_code == 0, res.output
    assert (len(screen.kwargs), screen.runs) == (1, 1)


def test_watch_with_latest_project(app: InMemoryApp, tmp_path: Path) -> None:
    asyncio.run(_seed_status_project(app, tmp_path))
    screen = RecordingTuiApp()

    res = runner.invoke(
        Main.app, ["watch"], obj=app.composition(on_a_terminal=lambda: True, dashboard_app=screen)
    )

    assert res.exit_code == 0, res.output
    assert (len(screen.kwargs), screen.runs) == (1, 1)


def test_watch_with_explicit_project(app: InMemoryApp, tmp_path: Path) -> None:
    pid = asyncio.run(_seed_status_project(app, tmp_path))
    screen = RecordingTuiApp()

    res = runner.invoke(
        Main.app,
        ["watch", str(pid)],
        obj=app.composition(on_a_terminal=lambda: True, dashboard_app=screen),
    )

    assert res.exit_code == 0, res.output
    assert (len(screen.kwargs), screen.runs) == (1, 1)


def test_deploy_status_no_deployment_events(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("no-dep-ev", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["deploy", "status", str(pid)], obj=app.composition())
    assert res.exit_code == 0, res.output
    assert "(none)" in res.output


def test_deploy_status_event_without_endpoint(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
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
    res = runner.invoke(Main.app, ["deploy", "status", str(pid)], obj=app.composition())
    assert res.exit_code == 0, res.output
    assert "(none)" in res.output


def test_deploy_inspect_no_spec_events(app: InMemoryApp, tmp_path: Path) -> None:
    async def seed() -> UUID:
        async with app.open_app() as resources:
            p = await resources.projects.create("no-spec-ev", tmp_path, max_cycles=1, config={})
            return p.project_id

    pid = asyncio.run(seed())
    res = runner.invoke(Main.app, ["deploy", "inspect", str(pid)], obj=app.composition())
    assert res.exit_code == 0, res.output
    assert "default" in res.output


def test_install_rejects_an_unknown_dependency(app: InMemoryApp) -> None:
    res = runner.invoke(
        Main.app, ["install", "--only", "no-such-dependency"], obj=app.composition()
    )

    assert res.exit_code == 2
    assert "known:" in res.output


def test_install_postgres_reports_success(app: InMemoryApp) -> None:
    from vibey.infrastructure.engine.models.postgres_version import PostgresVersion

    status = PostgresStatus(
        installed=True,
        running=True,
        supported=True,
        version=PostgresVersion(18, 4),
        detail="PostgreSQL 18.4 is accepting local connections",
    )
    postgres = FakePostgresLocalService(status)

    res = runner.invoke(
        Main.app, ["install", "--postgres"], obj=app.composition(postgres_local=lambda: postgres)
    )

    assert res.exit_code == 0, res.output
    assert postgres.installs == 1
    assert "READY" in res.output
    assert "VIBEY_PG_URL" in res.output


def test_install_postgres_reports_failure(app: InMemoryApp) -> None:
    postgres = FakePostgresLocalService()
    postgres.fail_install("no package manager")

    res = runner.invoke(
        Main.app, ["install", "--postgres"], obj=app.composition(postgres_local=lambda: postgres)
    )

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


def test_cluster_doctor_rejects_local_postgres_install_flag(app: InMemoryApp) -> None:
    res = runner.invoke(
        Main.app, ["doctor", "--cluster", "--install-postgres"], obj=app.composition()
    )

    assert res.exit_code == 2
    assert "local doctor" in res.output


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
    assert on(EngineId.CLAUDELOOP_LOCAL) is False

    (tmp_path / "vibey.toml").write_text("[features]\nqwenloop = false\n", encoding="utf-8")
    assert on(EngineId.QWENLOOP) is False

    (tmp_path / "vibey.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    assert on(EngineId.QWENLOOP) is False  # no features table

    # A malformed config reports "off" rather than crashing a health check.
    (tmp_path / "vibey.toml").write_text("this is not toml {{{", encoding="utf-8")
    assert on(EngineId.QWENLOOP) is False


def test_doctor_unknown_engine(app: InMemoryApp) -> None:
    res = runner.invoke(Main.app, ["doctor", "--engine", "nonexistent"], obj=app.composition())
    assert res.exit_code == 1
    assert "Unknown engine: nonexistent\n" in res.output


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
def test_doctor_names_the_decision_that_retired_an_engine(app: InMemoryApp, retired: str) -> None:
    res = runner.invoke(Main.app, ["doctor", "--engine", retired], obj=app.composition())
    assert res.exit_code == 1
    assert f"Unknown engine: {retired} -- {retired} was retired by ADR-0078" in res.output


def test_worker_auto_answer_refuses_to_serve_every_project(app: InMemoryApp) -> None:
    res = runner.invoke(
        Main.app, ["worker", "--auto-answer", "--all-projects"], obj=app.composition()
    )
    assert res.exit_code == 2
    assert "use --project, not --all-projects" in res.output


def test_worker_refuses_to_start_when_brave_is_named_the_provider(app: InMemoryApp) -> None:
    result = runner.invoke(
        Main.app,
        ["worker", "--once"],
        env={"VIBEY_SEARCH_PROVIDER": "brave", "VIBEY_BRAVE_API_KEY": "fake-k"},
        obj=app.composition(),
    )
    assert result.exit_code == 2
    assert "VIBEY_SEARCH_PROVIDER" in result.output and "backup" in result.output
    assert "fake-k" not in result.output


def test_worker_refuses_to_start_with_a_web_search_setting_it_cannot_read(app: InMemoryApp) -> None:
    result = runner.invoke(
        Main.app,
        ["worker", "--once"],
        env={"VIBEY_SEARCH_PROVIDER": "bing", "VIBEY_BRAVE_API_KEY": "k"},
        obj=app.composition(),
    )
    assert result.exit_code == 2
    assert "VIBEY_SEARCH_PROVIDER" in result.output
