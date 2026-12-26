# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey ledger export --billing` writes the file `vibey-gh forecast` reads (#789)."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import typer
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from vibey.application.engine.services.ledger_budget_source import LedgerBudgetSource
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.forecast_billing_location import ForecastBillingLocation
from vibey.cli.engine.services.interfaces.forecast_billing_location_interface import (
    ForecastBillingLocationInterface,
)
from vibey.cli.engine.services.ledger_export_command import LedgerExportCommand
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.jsonl_shard_store import JsonlShardStore
from vibey.infrastructure.gh.services.billing_ledger_reader import BillingLedgerReader

T0 = datetime(2026, 9, 18, 12, 0, tzinfo=UTC)
runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1", "COLUMNS": "300"})


def _drafts(project_id: UUID) -> list[LedgerEventDraft]:
    rows: list[tuple[EventKind, Phase, EngineId | None, dict[str, object], Provenance]] = [
        (
            EventKind.PHASE_TRANSITIONED,
            Phase.DESIGN,
            None,
            {"from": "intake", "to": "design", "cycle": 1},
            Provenance.TRUSTED,
        ),
        (
            EventKind.BUDGET_SPENT,
            Phase.DESIGN,
            EngineId.CLAUDELOOP,
            {"dollars": 1.5, "turns": 3},
            Provenance.TRUSTED,
        ),
        (
            EventKind.PHASE_TRANSITIONED,
            Phase.BUILD,
            None,
            {"from": "design", "to": "build", "cycle": 1},
            Provenance.TRUSTED,
        ),
        (
            EventKind.TURN_COMPLETED,
            Phase.BUILD,
            EngineId.CLAUDELOOP,
            {"cost_usd": 2.5, "text": "private output"},
            Provenance.AGENT,
        ),
        (
            EventKind.DECISION_RECORDED,
            Phase.BUILD,
            None,
            {"decision_id": "d1", "title": "use Postgres"},
            Provenance.TRUSTED,
        ),
    ]
    return [
        LedgerEventDraft(
            project_id=project_id,
            cycle=1,
            phase=phase,
            kind=kind,
            engine_id=engine_id,
            job_id=None,
            causation_id=None,
            correlation_id=uuid4(),
            provenance=provenance,
            produced_at=T0 + timedelta(seconds=60 * index),
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
        for index, (kind, phase, engine_id, payload, provenance) in enumerate(rows)
    ]


async def _seed(app: InMemoryApp, repo_path: Path) -> UUID:
    repo_path.mkdir(parents=True, exist_ok=True)
    async with app.open_app() as resources:
        project = await resources.projects.create("billing", repo_path, max_cycles=3, config={})
        for draft in _drafts(project.project_id):
            await resources.ledger.append(draft)
    return project.project_id


def _repo(tmp_path: Path, config: str = "") -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".vibey-gh.toml").write_text(config, encoding="utf-8")
    return repo


def _export(app: InMemoryApp, project_id: UUID, out: Path | None = None) -> None:
    command = LedgerExportCommand(open_app=app.open_app)
    asyncio.run(command.run(project_id, out, billing=True))


def test_billing_export_writes_the_forecast_billing_ledger_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app, repo = InMemoryApp(), _repo(tmp_path)
    project_id = asyncio.run(_seed(app, repo))

    _export(app, project_id)

    path = repo / ".vibey" / "billing-ledger.jsonl"
    assert capsys.readouterr().out.startswith("exported 4 of 5 ledger event(s)")
    assert "private output" not in path.read_text(encoding="utf-8")


def test_the_billing_ledger_round_trips_through_vibey_gh_reader(tmp_path: Path) -> None:
    app, repo = InMemoryApp(), _repo(tmp_path)
    project_id = asyncio.run(_seed(app, repo))
    _export(app, project_id)

    snapshot = BillingLedgerReader().read(repo / ".vibey" / "billing-ledger.jsonl")

    assert snapshot.problems == ()
    assert snapshot.usage.dollars == 4.0
    assert snapshot.usage.turn_completed_events == 1
    assert snapshot.usage.budget_turns == 3
    assert snapshot.usage.phase_transition_events == 2
    assert snapshot.usage.ledger_events == 4
    assert snapshot.usage.elapsed_seconds == 180.0

    async def _spent() -> None:
        async with app.open_app() as resources:
            budget = await LedgerBudgetSource(resources.ledger).current(project_id, 1)
        assert (budget.dollars_spent, budget.turns_spent) == (4.0, 4)

    asyncio.run(_spent())


def test_the_configured_billing_ledger_path_is_honoured(tmp_path: Path) -> None:
    app = InMemoryApp()
    repo = _repo(tmp_path, '[estimate.forecast]\nbilling_ledger = "ledger/billing.jsonl"\n')
    project_id = asyncio.run(_seed(app, repo))

    _export(app, project_id)

    assert (repo / "ledger" / "billing.jsonl").is_file()
    assert not (repo / ".vibey" / "billing-ledger.jsonl").exists()


def test_an_absolute_configured_path_is_used_as_is(tmp_path: Path) -> None:
    absolute = tmp_path / "elsewhere.jsonl"
    repo = _repo(tmp_path, f'[estimate.forecast]\nbilling_ledger = "{absolute}"\n')

    assert ForecastBillingLocation().resolve(repo) == absolute


def test_an_explicit_out_wins_over_the_forecast_path(tmp_path: Path) -> None:
    app, repo = InMemoryApp(), _repo(tmp_path)
    project_id = asyncio.run(_seed(app, repo))

    _export(app, project_id, tmp_path / "x.jsonl")

    assert (tmp_path / "x.jsonl").is_file()
    assert not (repo / ".vibey").exists()


def test_re_exporting_the_same_project_replaces_its_billing_ledger(tmp_path: Path) -> None:
    app, repo = InMemoryApp(), _repo(tmp_path)
    project_id = asyncio.run(_seed(app, repo))

    _export(app, project_id)
    _export(app, project_id)

    lines = (repo / ".vibey" / "billing-ledger.jsonl").read_text(encoding="utf-8").splitlines()
    assert sum('"shard"' in line for line in lines) == 1


def test_a_file_that_is_not_a_shard_is_replaced(tmp_path: Path) -> None:
    app, repo = InMemoryApp(), _repo(tmp_path)
    project_id = asyncio.run(_seed(app, repo))
    path = repo / ".vibey" / "billing-ledger.jsonl"
    path.parent.mkdir()
    path.write_text("not a shard\n", encoding="utf-8")

    _export(app, project_id)

    assert JsonlShardStore().read(path).header.project_id == project_id


def test_another_projects_billing_ledger_is_never_replaced(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app, repo = InMemoryApp(), _repo(tmp_path)
    first = asyncio.run(_seed(app, repo / "a"))
    second = asyncio.run(_seed(app, repo / "b"))
    _export(app, first)
    path = repo / ".vibey" / "billing-ledger.jsonl"
    before = path.read_bytes()

    with pytest.raises(typer.Exit) as raised:
        _export(app, second)

    assert raised.value.exit_code == 1
    assert f"holds the billing ledger of project {first}" in capsys.readouterr().out
    assert path.read_bytes() == before


def test_an_unreadable_forecast_configuration_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app, repo = InMemoryApp(), _repo(tmp_path, "x = [\n")
    project_id = asyncio.run(_seed(app, repo))

    with pytest.raises(typer.Exit) as raised:
        _export(app, project_id)

    assert raised.value.exit_code == 1
    assert "cannot find the forecast's billing ledger" in capsys.readouterr().out


def test_the_public_shard_still_needs_out() -> None:
    result = runner.invoke(Main.app, ["ledger", "export", str(uuid4())])

    assert result.exit_code == 2
    assert "pass --out FILE" in result.output


def test_the_location_satisfies_its_seam() -> None:
    assert isinstance(ForecastBillingLocation(), ForecastBillingLocationInterface)
