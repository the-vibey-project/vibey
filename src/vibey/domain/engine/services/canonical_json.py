# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from decimal import Decimal

from vibey.domain.engine.services.interfaces.canonical_json_interface import CanonicalJsonInterface

type JsonValue = None | bool | int | Decimal | str | list[JsonValue] | dict[str, JsonValue]


class CanonicalJson(CanonicalJsonInterface):
    """One encoding per value: keys sorted, no spaces, ASCII, numbers exact.

    The ledger's `canonical_bytes` renders a `Decimal` as a quoted string, which would turn
    a `numeric` cost or a number inside an event's payload into text on the way through;
    this keeps every number the number PostgreSQL wrote."""

    def dumps(self, value: JsonValue) -> str:
        if value is None:
            return "null"
        if value is True:
            return "true"
        if value is False:
            return "false"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, Decimal):
            if not value.is_finite():
                raise ValueError(f"{value} has no JSON form")
            return str(value)
        if isinstance(value, str):
            return json.dumps(value)
        if isinstance(value, list):
            return "[" + ",".join(self.dumps(item) for item in value) + "]"
        if isinstance(value, dict):
            return (
                "{"
                + ",".join(json.dumps(k) + ":" + self.dumps(value[k]) for k in sorted(value))
                + "}"
            )
        raise TypeError(f"{type(value).__name__} is not a JSON value")

    def loads(self, text: str | bytes) -> JsonValue:
        """JSON text as values, every number with a fraction or exponent a `Decimal`."""
        loaded: JsonValue = json.loads(text, parse_float=Decimal)
        return loaded
