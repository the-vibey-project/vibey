# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.engine.models.surface_operation_record import SurfaceOperationRecord
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState
from vibey.infrastructure.engine.repositories.interfaces.json_column_interface import (
    JsonColumnInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.surface_operation_row_mapper_interface import (
    SurfaceOperationRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.json_column import JsonColumn


class SurfaceOperationRowMapper(SurfaceOperationRowMapperInterface):
    def __init__(self, json: JsonColumnInterface | None = None) -> None:
        self._json = JsonColumn() if json is None else json

    def result(self, raw: object) -> object:
        # Stored as {"value": ...}, so that a result which is a string or a number
        # is still an object at the top of the column.
        wrapped = self._json.optional_mapping(raw)
        return None if wrapped is None else wrapped["value"]

    def to_record(self, row: Mapping[str, Any]) -> SurfaceOperationRecord:
        return SurfaceOperationRecord(
            surface=row["surface"],
            op_id=row["op_id"],
            operation=row["operation"],
            request_digest=row["request_digest"],
            state=SurfaceOperationState(row["state"]),
            result=self.result(row["result"]),
            detail=row["detail"],
            request_id=row["request_id"],
            instance=row["instance"],
            attempts=row["attempts"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
