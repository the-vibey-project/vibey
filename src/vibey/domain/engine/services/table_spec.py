# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.conflict_rule import ConflictRule
from vibey.domain.engine.services.interfaces.table_spec_interface import TableSpecInterface


@dataclass(frozen=True)
class TableSpec(TableSpecInterface):
    """One synced table: its key, its conflict rule, and what applying it needs.

    `newest_by` is the timestamp column `ConflictRule.NEWEST` compares; `deferred` are
    columns that reference rows of the same table, written once every row is in;
    `sequences` are `(column, sequence)` pairs the sequence must be advanced past."""

    name: str
    key: tuple[str, ...]
    rule: ConflictRule = ConflictRule.REFUSE
    newest_by: str = ""
    append_only: bool = False
    deferred: tuple[str, ...] = ()
    sequences: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not self.key:
            raise ValueError(f"table {self.name!r} needs a key")
        if self.rule is ConflictRule.NEWEST and not self.newest_by:
            raise ValueError(f"table {self.name!r}: the newest rule needs newest_by")
        if self.append_only and self.rule is not ConflictRule.REFUSE:
            raise ValueError(f"table {self.name!r} is append-only: its rule is refuse")

    def with_rule(self, rule: ConflictRule) -> TableSpec:
        """This table under another rule; refuses one its table cannot take."""
        return TableSpec(
            self.name,
            self.key,
            rule,
            self.newest_by,
            self.append_only,
            self.deferred,
            self.sequences,
        )
