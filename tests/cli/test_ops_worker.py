# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The worker, recover, watch and operator command tests that run on the in-memory app (#429).

Moved from the old operational command tests; no PostgreSQL."""

import asyncio
import dataclasses
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from tests.fakes.cli import (
    RecordingOperatorRunner,
    RecordingTuiApp,
)
from tests.fakes.process import FakeExecutableLocator
from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.domain.engine.models.circuit_state import CircuitState
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job
from vibey.infrastructure.engine.services.measuring_ollama_transport import (
    MeasuringOllamaTransport,
)
from vibey.infrastructure.engine.services.urllib_ollama_transport import UrllibOllamaTransport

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


@pytest.mark.parametrize("retired", ["cursorloop", "agyloop"])
def test_worker_refuses_an_allow_list_naming_a_retired_engine(
    app: InMemoryApp, retired: str
) -> None:
    """ADR-0078 retired cursorloop and agyloop. A worker started with one in `--engines`
    is refused before anything is built, and the refusal names the decision."""
    res = runner.invoke(
        Main.app, ["worker", "--once", "--engines", f"claudeloop,{retired}"], obj=app.composition()
    )
    assert res.exit_code == 2, res.output
    assert f"Invalid engine: '{retired}' is not a valid EngineId -- " in res.output
    assert "ADR-0078" in res.output
    assert "worker started" not in res.output


def test_watch_state_fetcher_is_invoked(app: InMemoryApp, tmp_path: Path) -> None:
    pid = asyncio.run(_seed_status_project(app, tmp_path))
    screen = RecordingTuiApp()

    res = runner.invoke(
        Main.app,
        ["watch", str(pid)],
        obj=app.composition(on_a_terminal=lambda: True, dashboard_app=screen),
    )

    assert res.exit_code == 0, res.output
    assert screen.runs == 1
    assert callable(screen.kwargs[0]["state_fetcher"])


def test_worker_rejects_unknown_azure_mode(app: InMemoryApp) -> None:
    res = runner.invoke(Main.app, ["worker", "--azure", "gcp"], obj=app.composition())
    assert res.exit_code == 2
    assert "memory" in res.output and "az" in res.output


def test_worker_without_wait_still_exits_when_no_project_exists(app: InMemoryApp) -> None:
    """The one-shot CLI default stays honest: nothing to work on is an
    error, not a hang."""
    res = runner.invoke(Main.app, ["worker"], obj=app.composition())

    assert res.exit_code == 1
    assert "no projects found" in res.output


def test_doctor_cluster_refuses_a_worker_flag_the_worker_would_refuse(app: InMemoryApp) -> None:
    res = runner.invoke(
        Main.app, ["doctor", "--cluster", "--engines", "gpt"], obj=app.composition()
    )

    assert res.exit_code == 2
    assert "Invalid worker flag" in res.output


@pytest.mark.parametrize("flag", [["--engines", "claudeloop"], ["--provider", "scripted"]])
def test_doctor_worker_flags_without_cluster_are_refused_not_ignored(
    app: InMemoryApp, flag: list[str]
) -> None:
    """Silently dropping them would read as a check that ran."""
    res = runner.invoke(Main.app, ["doctor", *flag], obj=app.composition())

    assert res.exit_code == 2
    assert "apply only with --cluster" in res.output


def test_doctor_cluster_exits_nonzero_when_the_database_is_unreachable(
    app: InMemoryApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A preflight that reported success against a database nobody reached
    would be worse than no preflight."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://nobody@127.0.0.1:1/nothing")

    res = runner.invoke(
        Main.app,
        ["doctor", "--cluster"],
        obj=app.composition(locator=FakeExecutableLocator({})),
    )

    assert res.exit_code == 1
    assert "FAIL database" in res.output


def test_operator_command_runs_the_operator_scoped_to_a_namespace(app: InMemoryApp) -> None:
    operator = RecordingOperatorRunner()

    res = runner.invoke(
        Main.app,
        ["operator", "--namespace", "vibey"],
        obj=app.composition(operator_runner=operator),
    )

    assert res.exit_code == 0, res.output
    assert operator.namespaces == ["vibey"]


def test_operator_command_explains_itself_when_the_extra_is_not_installed(app: InMemoryApp) -> None:
    """kopf is an optional extra, so the failure mode has to name the fix
    rather than surfacing a raw ImportError traceback."""

    class _WithoutTheExtra(CliComposition):
        @property
        def operator_runner(self) -> Callable[..., None]:
            raise ImportError("No module named 'kopf'")

    res = runner.invoke(Main.app, ["operator"], obj=_WithoutTheExtra())

    assert res.exit_code == 1
    assert "vibey-engine[operator]" in res.output


async def test_recorded_spend_is_visible_to_the_budget_brake(
    app: InMemoryApp, tmp_path: Path
) -> None:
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

    async with app.open_app() as resources:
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


def test_recover_no_args(app: InMemoryApp) -> None:
    result = runner.invoke(Main.app, ["recover"], obj=app.composition())
    assert result.exit_code == 1
    assert "Must specify either --project <id> or --all" in result.stdout


def test_doctor_record_refuses_a_project_whose_engine_environment_is_forbidden(
    app: InMemoryApp,
    tmp_path: Path,
) -> None:
    async def seed() -> None:
        async with app.open_app() as resources:
            await resources.projects.create(
                "forbidden-env-proj",
                tmp_path,
                max_cycles=1,
                config={"engine_environment": {"allow": ["VIBEY_PG_URL"]}},
            )

    asyncio.run(seed())
    res = runner.invoke(
        Main.app, ["doctor", "--record", "--engine", "codexloop"], obj=app.composition()
    )

    assert res.exit_code != 0
    assert "VIBEY_PG_URL" in res.output


def test_worker_auto_accept_design_refuses_to_serve_every_project(app: InMemoryApp) -> None:
    res = runner.invoke(
        Main.app, ["worker", "--auto-accept-design", "--all-projects"], obj=app.composition()
    )
    assert res.exit_code == 2
    assert "use --project, not --all-projects" in res.output


def test_worker_accept_spec_json_needs_the_flag_it_belongs_to(
    app: InMemoryApp, tmp_path: Path
) -> None:
    res = runner.invoke(
        Main.app,
        ["worker", "--accept-spec-json", str(tmp_path / "spec.json")],
        obj=app.composition(),
    )
    assert res.exit_code == 2
    assert "belongs to --auto-accept-design" in res.output


def test_worker_auto_accept_design_refuses_a_spec_file_it_cannot_read(
    app: InMemoryApp, tmp_path: Path
) -> None:
    broken = tmp_path / "spec.json"
    broken.write_text("{not json")
    missing = tmp_path / "nowhere.json"

    for path in (broken, missing):
        res = runner.invoke(
            Main.app,
            ["worker", "--auto-accept-design", "--accept-spec-json", str(path)],
            obj=app.composition(),
        )
        assert res.exit_code == 2
        assert f"--accept-spec-json {path}: cannot be read as a spec" in res.output


def test_worker_acceptance_flags_refuse_to_serve_every_project(app: InMemoryApp) -> None:
    for flag in (
        "--auto-accept-review",
        "--auto-finish-local",
        "--auto-accept-all",
        "--auto-publish",
    ):
        res = runner.invoke(Main.app, ["worker", flag, "--all-projects"], obj=app.composition())
        assert res.exit_code == 2, flag
        assert "use --project, not --all-projects" in res.output


def test_worker_auto_accept_all_takes_the_reviewed_spec_file_a_lone_flag_cannot(
    app: InMemoryApp,
) -> None:
    res = runner.invoke(
        Main.app,
        ["worker", "--auto-accept-review", "--accept-spec-json", "x.json"],
        obj=app.composition(),
    )
    assert res.exit_code == 2
    assert "belongs to --auto-accept-design" in res.output


@pytest.mark.parametrize(
    ("argv", "said"),
    [
        (["--cloud", "gcp"], "--cloud must be 'memory' or 'cli'"),
        (["--cloud", "cli", "--azure", "az"], "pass only --cloud"),
    ],
)
def test_worker_refuses_bad_cloud_flags(app: InMemoryApp, argv: list[str], said: str) -> None:
    res = runner.invoke(Main.app, ["worker", *argv], obj=app.composition())

    assert res.exit_code == 2, res.output
    assert said in res.output


def test_worker_help_offers_cloud_and_hides_the_azure_alias(app: InMemoryApp) -> None:
    res = runner.invoke(
        Main.app, ["worker", "--help"], env={"COLUMNS": "200"}, obj=app.composition()
    )

    assert res.exit_code == 0
    assert "--cloud" in res.output
    assert "--azure" not in res.output


async def test_the_local_models_transport_is_measured_only_with_a_port(app: InMemoryApp) -> None:
    async with app.open_app() as resources:
        measured = Main._ollama_transport(resources)
        plain = Main._ollama_transport(dataclasses.replace(resources, measurements=None))

    assert isinstance(measured, MeasuringOllamaTransport)
    assert isinstance(plain, UrllibOllamaTransport)


def test_status_names_its_object_source_and_cutoff(app: InMemoryApp, tmp_path: Path) -> None:
    """10.f: the text says what the status is about, where it was read, and when."""
    project_id = asyncio.run(_seed_status_project(app, tmp_path))

    res = runner.invoke(Main.app, ["status", str(project_id)], obj=app.composition())

    assert res.exit_code == 0, res.output
    lines = res.stdout.splitlines()
    status = lines[next(i for i, line in enumerate(lines) if line.startswith("Repo: ")) + 1]
    assert status.startswith(
        f"Status: project {project_id}: active (ready 1, leased 0) — scope: cycle 1; "
        "source: store-snapshot (project, job and engine_health rows; ledger"
    ), status
    assert datetime.fromisoformat(status.split("; cutoff: ")[1]).utcoffset() is not None


def test_status_json_carries_the_evidence_claim(app: InMemoryApp, tmp_path: Path) -> None:
    project_id = asyncio.run(_seed_status_project(app, tmp_path))

    before = datetime.now(UTC)
    res = runner.invoke(Main.app, ["status", "--json", str(project_id)], obj=app.composition())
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


def test_worker_reads_paidloop_in_the_allow_list_as_its_default_adapter(app: InMemoryApp) -> None:
    """`--azure bogus` makes `worker` exit 2 after the allow-list is read and before it
    connects to anything."""
    res = runner.invoke(
        Main.app, ["worker", "--engines", "paidloop", "--azure", "bogus"], obj=app.composition()
    )

    assert res.exit_code == 2, res.output
    assert "Invalid engine" not in res.output
    assert "--azure must be 'memory' or 'az'" in res.output
