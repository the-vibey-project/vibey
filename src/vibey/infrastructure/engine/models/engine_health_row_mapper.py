# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from typing import Any

from vibey.application.engine.contracts.engine_health_record import EngineHealthRecord
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
from vibey.domain.engine.services.circuit import Circuit
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)


class EngineHealthRowMapper:
    """Turns one `engine_health` row into an `EngineHealthRecord`.

    The `engine_id` column is text, so a newer vibey adds an engine without a
    migration and its health rows reach every older worker at once -- #281's
    `claudeloop-local` is the first. The id is read forward-compatibly (vibey#287):
    a known one is its `EngineId` member, anything else an `UnrecognizedEngineId`
    carrying the stored text, never a `ValueError`. The selector skips such a row;
    `vibey status` and the dashboard still show it.

    (A known id must come back as the member, not the raw str: the raw str once
    propagated into RotationCursor and crashed `update_many`'s `.value` access the
    first time EngineSelector ran against real Postgres.)
    """

    def __init__(
        self,
        engines: StoredValueParserInterface[
            EngineId, UnrecognizedEngineId
        ] = Engine.engine_id_parser(),
    ) -> None:
        self._engines = engines

    def to_record(self, row: Mapping[str, Any]) -> EngineHealthRecord:
        return EngineHealthRecord(
            project_id=row["project_id"],
            engine_id=self._engines.parse(row["engine_id"]),
            installed=row["installed"],
            version=row["version"],
            conformance_ok=row["conformance_ok"],
            conformance_at=row["conformance_at"],
            auth_ok_at=row["auth_ok_at"],
            circuit=Circuit.CIRCUIT_STATE_PARSER.parse(row["circuit"]),
            capacity_state=row["capacity_state"],
            resets_at=row["resets_at"],
            probe_next_at=row["probe_next_at"],
            probe_attempt=row["probe_attempt"],
            consecutive_fail=row["consecutive_fail"],
            ewma_failure=row["ewma_failure"],
            cost_usd_cycle=float(row["cost_usd_cycle"]),
            selected_count=row["selected_count"],
            auth_detail=row.get("auth_detail"),
        )
