# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`JsonbPayload.stored_form`: the value a jsonb column hands back, worked out before the
digest is taken (vibey#1883). Held to PostgreSQL itself by the parametrised case below."""

import json
import math
from decimal import Decimal

import asyncpg
import pytest
from hypothesis import given

from tests.ledger_strategies import json_payloads
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.services.jsonb_payload import JsonbPayload

REWRITTEN = [1e16, 1e20, 1.5e300, 1.7976931348623157e308, -1e16, -0.0]
KEPT = [0.0, 1.0, 1e15, -1.5, 1e-07, 5e-324, 0.1 + 0.2, 123456789.123, 2**63, 2**80]


@pytest.mark.parametrize("value", [1e16, 1e20, 1.5e300])
def test_a_float_written_with_a_positive_exponent_becomes_the_integer(value: float) -> None:
    stored = JsonbPayload.stored_form({"x": [value]})

    # The integer the *written* digits say, which is what jsonb's numeric holds: 1.5e+300
    # is 15 followed by 299 zeros, not the binary float's exact value.
    assert stored == {"x": [int(Decimal(repr(value)))]}
    assert type(stored["x"][0]) is int  # type: ignore[index]


def test_negative_zero_becomes_zero() -> None:
    stored = JsonbPayload.stored_form({"x": -0.0})

    assert math.copysign(1.0, stored["x"]) == 1.0  # type: ignore[arg-type]


@pytest.mark.parametrize("value", KEPT)
def test_every_other_number_is_unchanged(value: float) -> None:
    stored = JsonbPayload.stored_form({"x": value})["x"]

    assert (type(stored), repr(stored)) == (type(value), repr(value))


@given(json_payloads())
def test_the_stored_form_is_stable(payload: dict[str, object]) -> None:
    once = JsonbPayload.stored_form(payload)

    assert Ledger.canonical_bytes(JsonbPayload.stored_form(once)) == Ledger.canonical_bytes(once)


@pytest.mark.parametrize("value", [*REWRITTEN, *KEPT])
async def test_it_is_what_postgresql_hands_back(migrated_pool: asyncpg.Pool, value: float) -> None:
    text = await migrated_pool.fetchval("SELECT $1::jsonb", json.dumps({"x": value}))
    stored = JsonbPayload.stored_form({"x": value})

    assert Ledger.canonical_bytes(stored) == Ledger.canonical_bytes(json.loads(text))
