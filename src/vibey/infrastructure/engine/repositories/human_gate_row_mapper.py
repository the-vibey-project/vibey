# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One `human_gate` row as a `HumanGateRecord`."""

from collections.abc import Mapping
from typing import Any

from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.infrastructure.engine.repositories.interfaces.human_gate_row_mapper_interface import (
    HumanGateRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.json_column_interface import (
    JsonColumnInterface,
)
from vibey.infrastructure.engine.repositories.json_column import JsonColumn


class HumanGateRowMapper(HumanGateRowMapperInterface):
    def __init__(self, *, columns: JsonColumnInterface | None = None) -> None:
        self._columns = JsonColumn() if columns is None else columns

    def read(self, row: Mapping[str, Any]) -> HumanGateRecord:
        return HumanGateRecord(
            gate_id=row["gate_id"],
            project_id=row["project_id"],
            job_id=row["job_id"],
            kind=row["kind"],
            prompt=row["prompt"],
            options=tuple(self._columns.sequence(row["options"])),
            default_answer=row["default_answer"],
            answer=self._columns.optional_mapping(row["answer"]),
            raised_at=row["raised_at"],
            timeout_at=row["timeout_at"],
            answered_at=row["answered_at"],
            answered_by=row["answered_by"],
            answer_request_id=row["answer_request_id"],
        )
