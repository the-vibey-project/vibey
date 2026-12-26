# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The fleet ledger project's one statement, read off the seam (no database, #646)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from tests.fakes.orm import FakeConnection, FakeOrm
from vibey.infrastructure.engine.repositories.fleet_ledger_project import FleetLedgerProject
from vibey.infrastructure.engine.repositories.interfaces.fleet_ledger_project_interface import (
    FleetLedgerProjectInterface,
)

_ID = uuid4()


async def test_ensure_inserts_once_and_remembers() -> None:
    orm = FakeOrm()
    fleet = FleetLedgerProject(orm, project_id=_ID)

    assert await fleet.ensure() == _ID
    assert await fleet.ensure() == _ID

    assert len(orm.connection.statements) == 1
    assert fleet.project_id == _ID


async def test_the_insert_does_nothing_on_conflict_and_dates_the_row_at_the_epoch() -> None:
    orm = FakeOrm()

    await FleetLedgerProject(orm, project_id=_ID).ensure()

    compiled = orm.connection.statements[0].compile(  # type: ignore[attr-defined]
        dialect=postgresql.dialect()
    )
    assert "ON CONFLICT (id) DO NOTHING" in str(compiled)
    assert compiled.params["repo_path"] == f"vibey-fleet:{_ID}"
    assert compiled.params["phase"] == "done"
    assert compiled.params["created_at"] == datetime(1970, 1, 1, tzinfo=UTC)


class _DownOnce(FakeOrm):
    """A seam whose first transaction cannot be opened."""

    def __init__(self) -> None:
        super().__init__()
        self._down = True

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[FakeConnection]:
        if self._down:
            self._down = False
            raise ConnectionError("down")
        yield self.connection


async def test_a_failed_ensure_is_tried_again() -> None:
    orm = _DownOnce()
    fleet = FleetLedgerProject(orm, project_id=_ID)

    with pytest.raises(ConnectionError):
        await fleet.ensure()
    assert await fleet.ensure() == _ID

    assert len(orm.connection.statements) == 1


def test_fleet_ledger_project_satisfies_its_interface() -> None:
    assert isinstance(FleetLedgerProject(FakeOrm(), project_id=_ID), FleetLedgerProjectInterface)
