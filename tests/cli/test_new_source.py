# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey new --source-url` records where the work was found, as a ledger event (#839)."""

import asyncio
from pathlib import Path
from uuid import UUID

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp, InMemoryResourcesFactory
from vibey.cli.engine.controllers.main import Main
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation

URL = "https://codeberg.org/o/r/issues/7"


def _new(app: InMemoryApp, repo: Path, *args: str):  # type: ignore[no-untyped-def]
    command = ["new", "w", "--repo", str(repo), "--ignore-sabbath", *args]
    return CliRunner().invoke(Main.app, command, obj=app.composition())


def _project_id(output: str) -> UUID:
    return UUID(output.splitlines()[0].removeprefix("project "))


def _sources(app: InMemoryApp, project_id: UUID) -> list[LedgerEvent]:
    async def read() -> list[LedgerEvent]:
        async with app.open_app() as resources:
            events = await resources.ledger.all_for_project(project_id)
        return [event for event in events if event.kind is EventKind.PROJECT_SOURCE_RECORDED]

    return asyncio.run(read())


def test_new_records_where_the_work_came_from(tmp_path: Path) -> None:
    app = InMemoryApp(InMemoryResourcesFactory())

    result = _new(
        app, tmp_path, "--source-url", URL, "--source-kind", "forge-issue", "--offer", "free"
    )

    assert result.exit_code == 0, result.output
    assert len(result.output.splitlines()) == 2
    project_id = _project_id(result.output)
    (event,) = _sources(app, project_id)
    assert event.payload == {"source_url": URL, "source_kind": "forge-issue", "offer": "free"}
    assert event.provenance is Provenance.UNTRUSTED
    assert event.correlation_id == DeliveryCorrelation().for_project(project_id).value


def test_new_without_a_source_records_nothing_new(tmp_path: Path) -> None:
    app = InMemoryApp(InMemoryResourcesFactory())

    result = _new(app, tmp_path)

    assert result.exit_code == 0, result.output
    assert _sources(app, _project_id(result.output)) == []


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("--offer", "free"), "give the URL too"),
        (("--source-kind", "bounty"), "give the URL too"),
        (("--source-url", URL, "--source-kind", "gig"), "must be one of forge-issue"),
        (("--source-url", "ftp://x"), "source url must be an http(s) URL"),
        (("--source-url", URL, "--offer", "x" * 501), "offer is longer than 500"),
    ],
)
def test_an_invalid_source_is_refused_before_a_project_exists(
    tmp_path: Path, args: tuple[str, ...], message: str
) -> None:
    app = InMemoryApp(InMemoryResourcesFactory())

    result = _new(app, tmp_path, *args)

    async def projects() -> int:
        async with app.open_app() as resources:
            return len(await resources.projects.list_all())

    assert result.exit_code == 2
    shown = " ".join(result.output.replace("│", " ").split())
    assert message in shown
    assert asyncio.run(projects()) == 0
