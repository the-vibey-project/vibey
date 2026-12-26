# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from typing import Any

from vibey.application.engine.contracts.rotation_cursor import RotationCursor
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)


class RotationCursorRowMapper:
    """Turns one `rotation_cursor` row into a `RotationCursor`, one way for every read.

    The `engine_id` column is text, so a newer vibey keeps a cursor for an engine
    this one has never heard of the moment it first selects it. The id is read
    forward-compatibly (vibey#287): such a cursor comes back under its stored id,
    never as a `ValueError`. The selector leaves it out, so it is never rewritten
    here either -- `update_many` only writes the cursors it was handed.
    """

    def __init__(
        self,
        engines: StoredValueParserInterface[
            EngineId, UnrecognizedEngineId
        ] = Engine.engine_id_parser(),
    ) -> None:
        self._engines = engines

    def to_cursor(self, row: Mapping[str, Any]) -> RotationCursor:
        return RotationCursor(
            project_id=row["project_id"],
            engine_id=self._engines.parse(row["engine_id"]),
            current=row["current"],
            order=row["order"],
        )
