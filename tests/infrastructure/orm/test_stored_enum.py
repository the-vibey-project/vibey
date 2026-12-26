# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A label a newer vibey added to a PostgreSQL enum reads back as its text (vibey#287; no database)."""

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import asyncpg

from vibey.infrastructure.engine.repositories.interfaces.stored_enum_interface import (
    StoredEnumInterface,
)
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.stored_enum import StoredEnum

ENUM_COLUMNS = (
    ("event", "phase"),
    ("event", "provenance"),
    ("job", "phase"),
    ("job", "state"),
    ("project", "phase"),
    ("handoff", "phase"),
    ("engine_health", "circuit"),
)


@pytest.mark.parametrize(("table", "column"), ENUM_COLUMNS)
def test_every_enum_column_reads_an_unknown_label_as_text(table: str, column: str) -> None:
    dialect: Any = asyncpg.dialect()
    kind: Any = OrmTables().table(table).c[column].type
    assert isinstance(kind, StoredEnum)
    assert isinstance(kind, StoredEnumInterface)

    processor = kind.dialect_impl(dialect).result_processor(dialect, None)

    assert processor is None, "no conversion: the driver's string is the value"
    target = OrmTables().table(table).c[column]
    statement = select(target).where(target == "triage")
    assert f"::{kind.impl_instance.name}" in str(statement.compile(dialect=dialect))
