# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One decoder for every JSON column."""

import json
from typing import Any

from vibey.infrastructure.engine.repositories.interfaces.json_column_interface import (
    JsonColumnInterface,
)


class JsonColumn(JsonColumnInterface):
    """Reads a `jsonb` value in either shape it can arrive in.

    Through SQLAlchemy's asyncpg dialect it is already decoded; through a raw asyncpg
    row it is text. While repositories move onto the ORM seam one at a time, a shared
    mapper meets both. vibey never stores a bare JSON string at the top of these
    columns (each holds an object or an array), so decoding a `str` is never ambiguous.
    """

    def decode(self, value: object) -> Any:
        if isinstance(value, (str, bytes, bytearray)):
            return json.loads(value)
        return value

    def mapping(self, value: object) -> dict[str, Any]:
        decoded = self.decode(value)
        if not isinstance(decoded, dict):
            raise TypeError(f"expected a JSON object, got {type(decoded).__name__}")
        return decoded

    def optional_mapping(self, value: object) -> dict[str, Any] | None:
        return None if value is None else self.mapping(value)

    def sequence(self, value: object) -> list[Any]:
        decoded = self.decode(value)
        if not isinstance(decoded, list):
            raise TypeError(f"expected a JSON array, got {type(decoded).__name__}")
        return decoded
