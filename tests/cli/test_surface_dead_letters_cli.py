# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey surface dead-letters`: the parked operations, read from the stores (#1011)."""

import asyncio
import json
from datetime import UTC, datetime, timedelta

import pytest
from typer.testing import CliRunner

from tests.fakes.app import InMemoryApp, InMemoryResourcesFactory
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.interfaces.surface_dead_letters_command_interface import (
    SurfaceDeadLettersCommandInterface,
)
from vibey.cli.engine.services.interfaces.surface_presenter_interface import (
    SurfacePresenterInterface,
)
from vibey.cli.engine.services.interfaces.surface_support_interface import SurfaceSupportInterface
from vibey.cli.engine.services.surface_dead_letters_command import SurfaceDeadLettersCommand
from vibey.cli.engine.services.surface_presenter import SurfacePresenter
from vibey.cli.engine.services.surface_support import SurfaceSupport
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry

_AT = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


def _entry(op_id: str, surface: str = "email", minutes: int = 0) -> SurfaceDeadLetterEntry:
    return SurfaceDeadLetterEntry(
        surface=surface,
        operation="send",
        op_id=op_id,
        request_id=f"r-{op_id}",
        dedupe_key=f"d-{op_id}",
        reason="failed",
        detail="refused",
        attempts=3,
        delivery_count=1,
        instance="lane-1",
        dead_lettered_at=_AT + timedelta(minutes=minutes),
        request={"args": {"to": "[redacted]"}},
        retained=surface == "email",
    )


def _app(*entries: SurfaceDeadLetterEntry, answer: str | None = None) -> InMemoryApp:
    app = InMemoryApp(InMemoryResourcesFactory())

    async def seed() -> None:
        async with app.open_app() as resources:
            store = resources.surface_dead_letters
            for entry in entries:
                await store.record(entry)
            for row in await store.recent():
                if row.op_id == answer:
                    await store.mark_answered(
                        row.id, answered_by="adam", requeue_request_id=None, at=_AT
                    )

    asyncio.run(seed())
    return app


def _run(app: InMemoryApp, *args: str):  # type: ignore[no-untyped-def]
    return CliRunner().invoke(Main.app, ["surface", "dead-letters", *args], obj=app.composition())


def test_dead_letters_lists_open_rows_newest_first() -> None:
    result = _run(_app(_entry("old"), _entry("new", "tracker", 5)))

    assert result.exit_code == 0, result.output
    first, second, count = result.output.splitlines()
    assert first.endswith(
        "2026-01-02 03:09:05 tracker.send reason=failed op=new attempts=3 retained=no"
    )
    assert second.endswith(
        "2026-01-02 03:04:05 email.send reason=failed op=old attempts=3 retained=yes"
    )
    assert count == "2 parked operations"


def test_all_includes_answered_rows() -> None:
    app = _app(_entry("open"), _entry("done", minutes=1), answer="done")

    open_only = _run(app)
    every = _run(app, "--all")

    assert "op=done" not in open_only.output
    assert open_only.output.splitlines()[-1] == "1 parked operation"
    assert every.output.splitlines()[0].endswith("answered 2026-01-02 03:04:05 by adam")
    assert every.output.splitlines()[-1] == "2 parked operations"


def test_an_empty_table_says_so() -> None:
    result = _run(_app())

    assert result.exit_code == 0, result.output
    assert result.output == "no parked operations\n"


def test_surface_filter_and_limit() -> None:
    app = _app(_entry("a"), _entry("b", "tracker", 1), _entry("c", minutes=2))

    assert "op=b" not in _run(app, "--surface", "email").output
    assert _run(app, "-n", "1").output.splitlines()[-1] == "1 parked operation"


def test_the_bus_is_refused_with_the_exemption_before_anything_is_opened() -> None:
    factory = InMemoryResourcesFactory()

    result = _run(InMemoryApp(factory), "--surface", "bus")

    assert result.exit_code == 2
    said = " ".join(result.output.replace("\u2502", " ").split())
    assert " ".join(SurfaceCatalogue.BUS_EXEMPT_MESSAGE.split()[:4]) in said
    with pytest.raises(AssertionError, match="not been opened"):
        _ = factory.persistence


def test_dead_letters_json_is_one_document() -> None:
    result = _run(_app(_entry("one")), "--json")

    assert result.exit_code == 0, result.output
    (row,) = json.loads(result.output)["dead_letters"]
    assert row["op_id"] == "one"
    assert row["request"] == {"args": {"to": "[redacted]"}}
    assert row["dead_lettered_at"] == "2026-01-02T03:04:05+00:00"
    assert set(row) >= {"id", "recorded_at", "answered_at", "answered_by", "detail"}


def test_the_bare_group_prints_its_help() -> None:
    result = CliRunner().invoke(Main.app, ["surface"])

    assert result.exit_code == 0, result.output
    assert "dead-letters" in result.output


def test_the_commands_satisfy_their_interfaces() -> None:
    assert isinstance(SurfaceSupport(), SurfaceSupportInterface)
    assert isinstance(SurfaceDeadLettersCommand(), SurfaceDeadLettersCommandInterface)
    assert isinstance(SurfacePresenter(), SurfacePresenterInterface)
