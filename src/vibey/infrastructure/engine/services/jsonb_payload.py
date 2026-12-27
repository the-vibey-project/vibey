# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a `jsonb` column hands back for a payload, worked out before it is written.

The ledger's digest has to be the digest of the payload as it will be read, and jsonb
does not keep every number as Python wrote it (vibey#1883). It holds a number as an
exact `numeric`, so a float Python writes with a positive exponent (|x| >= 1e16) comes
back as an integer, and `-0.0` comes back as `0.0`. Both the digest and the stored text
are taken from this form, so they cannot disagree. A payload with neither is digested
exactly as before, so every row already on the ledger still verifies.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from decimal import Decimal
from typing import cast

from vibey.infrastructure.engine.services.interfaces.jsonb_payload_interface import (
    JsonbPayloadInterface,
)


class JsonbPayload(JsonbPayloadInterface):
    @staticmethod
    def stored_form(payload: Mapping[str, object]) -> dict[str, object]:
        """The value a jsonb column hands back for `payload`.

        NaN, the infinities and U+0000 pass through untouched, for jsonb to refuse.
        """
        text = json.dumps(payload)
        return cast(dict[str, object], json.loads(text, parse_float=JsonbPayload._number))

    @staticmethod
    def _number(token: str) -> float | int:
        if "e+" in token:
            return int(Decimal(token))
        value = float(token)
        return value if value else 0.0
