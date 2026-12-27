# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey ledger search --all-projects` over the in-memory app (#639, sub-doctrine 7.a)."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import typer
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.ledger_search_command import LedgerSearchCommand
from vibey.cli.engine.services.ledger_search_presenter import LedgerSearchPresenter
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_search_result import LedgerSearchResult
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_query import LedgerQuery
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft

T0 = datetime(2026, 9, 18, 12, 0, tzinfo=UTC)
# A kind no store writes on its own, so a project's creation never adds a match.
KIND = EventKind.FINDING_RAISED


async def _append(resources: AppResources, project_id: UUID, minute: int) -> None:
    payload = {"minute": minute}
    await resources.ledger.append(
        LedgerEventDraft(
            project_id=project_id,
            cycle=1,
            phase=Phase.BUILD,
            kind=KIND,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=project_id,
            provenance=Provenance.TRUSTED,
            produced_at=T0 + timedelta(minutes=minute),
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
    )


async def _seed(app: InMemoryApp, tmp_path: Path) -> dict[str, UUID]:
    """`alpha` and `beta`, their events interleaved in time: a0, b1, a2."""
    async with app.open_app() as resources:
        ids = {}
        for name in ("alpha", "beta"):
            project = await resources.projects.create(
                name, tmp_path / name, max_cycles=5, config={}
            )
            ids[name] = project.project_id
        for minute, name in ((0, "alpha"), (1, "beta"), (2, "alpha")):
            await _append(resources, ids[name], minute)
        return ids


def _run(
    app: InMemoryApp,
    *,
    as_json: bool = False,
    limit: int = 50,
) -> None:
    command = LedgerSearchCommand(open_app=app.open_app)
    asyncio.run(
        command.run(
            None,
            LedgerQuery(kinds=frozenset({KIND}), limit=limit),
            as_json=as_json,
            all_projects=True,
        )
    )


def test_all_projects_names_each_events_project_oldest_first(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app = InMemoryApp()
    asyncio.run(_seed(app, tmp_path))
    _run(app)

    lines = capsys.readouterr().out.strip().splitlines()
    assert [line.split(" ", 1)[0] for line in lines[:3]] == ["alpha", "beta", "alpha"]
    assert all("FindingRaised" in line for line in lines[:3])
    assert lines[-1] == "3 matching events across 2 projects"


def test_one_match_in_one_project_is_counted_in_the_singular() -> None:
    project_id = uuid4()
    app = InMemoryApp()

    async def seed() -> LedgerSearchResult:
        async with app.open_app() as resources:
            await _append(resources, project_id, 0)
            return await resources.ledger_search.search_all(LedgerQuery())

    result = asyncio.run(seed())
    lines = LedgerSearchPresenter().human(result, projects={project_id: "alpha"})
    assert lines[-1] == "1 matching event across 1 project"


def test_all_projects_json_is_one_document_scoped_to_the_deployment(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app = InMemoryApp()
    ids = asyncio.run(_seed(app, tmp_path))
    _run(app, as_json=True)

    document = json.loads(capsys.readouterr().out)
    assert document["scope"] == "all-projects"
    assert "project_id" not in document
    assert document["truncated"] is False
    assert [record["project_id"] for record in document["events"]] == [
        str(ids["alpha"]),
        str(ids["beta"]),
        str(ids["alpha"]),
    ]


def test_all_projects_with_a_named_project_is_a_usage_error() -> None:
    @asynccontextmanager
    async def never_opened() -> AsyncIterator[AppResources]:
        raise AssertionError("opened")
        yield  # pragma: no cover

    command = LedgerSearchCommand(open_app=never_opened)
    with pytest.raises(typer.BadParameter, match="do not also name one"):
        asyncio.run(command.run(uuid4(), LedgerQuery(), as_json=False, all_projects=True))


def test_all_projects_with_a_named_project_exits_2() -> None:
    runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
    result = runner.invoke(Main.app, ["ledger", "search", str(uuid4()), "--all-projects"])
    assert result.exit_code == 2, result.output
    assert "--all-projects" in result.output


def test_all_projects_says_when_older_matches_were_left_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app = InMemoryApp()
    asyncio.run(_seed(app, tmp_path))
    _run(app, limit=2)

    out = capsys.readouterr().out.strip().splitlines()
    assert out[-1].startswith("showing the latest 2; older matches were left out")
    assert "across" not in out[-1]


def test_all_projects_with_no_events_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    _run(InMemoryApp())
    assert capsys.readouterr().out.strip() == "no events match"


def test_an_event_whose_project_is_gone_is_labelled_by_its_id(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = InMemoryApp()
    stranger = uuid4()

    async def seed() -> None:
        async with app.open_app() as resources:
            await _append(resources, stranger, 0)

    asyncio.run(seed())
    _run(app)

    assert capsys.readouterr().out.startswith(f"{str(stranger)[:8]} #")


def test_one_project_output_is_unchanged_without_project_names(tmp_path: Path) -> None:
    app = InMemoryApp()

    async def search() -> LedgerSearchResult:
        ids = await _seed(app, tmp_path)
        async with app.open_app() as resources:
            return await resources.ledger_search.search(
                ids["alpha"], LedgerQuery(kinds=frozenset({KIND}))
            )

    result = asyncio.run(search())
    lines = LedgerSearchPresenter().human(result)
    assert lines == LedgerSearchPresenter().human(result, projects=None)
    assert lines[0].startswith("#")
    assert lines[-1] == "2 matching events"
