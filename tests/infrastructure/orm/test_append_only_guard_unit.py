# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam's ledger guard, without a database (#605; the engine never connects)."""

from sqlalchemy import event
from sqlalchemy.ext.asyncio import create_async_engine

from vibey.infrastructure.engine.models.append_only_violation import AppendOnlyViolation
from vibey.infrastructure.engine.repositories.append_only_guard import AppendOnlyGuard
from vibey.infrastructure.engine.repositories.interfaces.append_only_guard_interface import (
    AppendOnlyGuardInterface,
)


def test_installing_twice_registers_one_listener() -> None:
    engine = create_async_engine("postgresql+asyncpg://u@h/db")
    guard = AppendOnlyGuard()

    guard.install(engine)
    guard.install(engine)

    assert event.contains(engine.sync_engine, "before_execute", guard._refuse)
    assert len(engine.sync_engine.dispatch.before_execute) == 1


def test_the_guard_is_declared() -> None:
    assert isinstance(AppendOnlyGuard(), AppendOnlyGuardInterface)


def test_the_violation_names_the_table_and_the_rule() -> None:
    violation = AppendOnlyViolation("event")

    assert violation.table == "event"
    assert "'event' is append-only" in str(violation)
