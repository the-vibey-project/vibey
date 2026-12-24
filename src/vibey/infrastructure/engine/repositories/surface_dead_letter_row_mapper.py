# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.engine.models.surface_dead_letter_record import SurfaceDeadLetterRecord
from vibey.infrastructure.engine.repositories.interfaces.json_column_interface import (
    JsonColumnInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.surface_dead_letter_row_mapper_interface import (
    SurfaceDeadLetterRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.json_column import JsonColumn


class SurfaceDeadLetterRowMapper(SurfaceDeadLetterRowMapperInterface):
    def __init__(self, json: JsonColumnInterface | None = None) -> None:
        self._json = JsonColumn() if json is None else json

    def request(self, raw: object) -> dict[str, Any]:
        """The stored request, whichever shape the column arrived in."""
        return self._json.mapping(raw)

    def to_record(self, row: Mapping[str, Any]) -> SurfaceDeadLetterRecord:
        return SurfaceDeadLetterRecord(
            id=row["id"],
            surface=row["surface"],
            operation=row["operation"],
            op_id=row["op_id"],
            request_id=row["request_id"],
            dedupe_key=row["dedupe_key"],
            reason=row["reason"],
            detail=row["detail"],
            attempts=row["attempts"],
            delivery_count=row["delivery_count"],
            instance=row["instance"],
            dead_lettered_at=row["dead_lettered_at"],
            request=self.request(row["request"]),
            retained=row["retained"],
            recorded_at=row["recorded_at"],
            answered_at=row["answered_at"],
            answered_by=row["answered_by"],
            requeue_request_id=row["requeue_request_id"],
        )
