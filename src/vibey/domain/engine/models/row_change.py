# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

type JsonValue = None | bool | int | Decimal | str | list[JsonValue] | dict[str, JsonValue]
type Row = Mapping[str, JsonValue]


@dataclass(frozen=True)
class RowChange:
    """One row going from `before` to `after`; None is the row's absence."""

    table: str
    key: str
    before: Row | None
    after: Row | None
