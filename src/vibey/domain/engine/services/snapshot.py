# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from vibey.domain.engine.services.interfaces.snapshot_interface import SnapshotInterface

type JsonValue = None | bool | int | Decimal | str | list[JsonValue] | dict[str, JsonValue]
type Row = Mapping[str, JsonValue]


@dataclass(frozen=True)
class Snapshot(SnapshotInterface):
    """Every synced row of one database, and the migrations it has applied.

    `tables` maps a table's name to its rows, each keyed by the canonical encoding of its
    primary key's values."""

    schema: tuple[str, ...]
    tables: Mapping[str, Mapping[str, Row]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # A table with no rows and a table not named are the same state.
        object.__setattr__(
            self, "tables", {name: rows for name, rows in self.tables.items() if rows}
        )

    def rows(self, table: str) -> Mapping[str, Row]:
        return self.tables.get(table, {})

    @property
    def row_count(self) -> int:
        return sum(len(rows) for rows in self.tables.values())
