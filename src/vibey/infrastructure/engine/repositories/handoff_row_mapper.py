# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One `handoff` row as the plain mapping its readers take."""

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.engine.repositories.interfaces.handoff_row_mapper_interface import (
    HandoffRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.json_column_interface import (
    JsonColumnInterface,
)
from vibey.infrastructure.engine.repositories.json_column import JsonColumn


class HandoffRowMapper(HandoffRowMapperInterface):
    def __init__(self, *, columns: JsonColumnInterface | None = None) -> None:
        self._columns = JsonColumn() if columns is None else columns

    def read(self, row: Mapping[str, Any]) -> dict[str, object]:
        return {
            "handoff_id": row["handoff_id"],
            "project_id": row["project_id"],
            "cycle": row["cycle"],
            "phase": row["phase"],
            "from_engine": row["from_engine"],
            "to_engine": row["to_engine"],
            "reason": row["reason"],
            "from_seq": row["from_seq"],
            "to_seq": row["to_seq"],
            "range_digest": row["range_digest"],
            "envelope": self._columns.mapping(row["envelope"]),
            "gate_mode": row["gate_mode"],
            "gate_attempts": row["gate_attempts"],
            "gate_violations": self._columns.sequence(row["gate_violations"]),
            "accepted": row["accepted"],
        }
