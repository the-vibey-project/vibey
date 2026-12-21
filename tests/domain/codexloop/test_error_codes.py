# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Table-driven OpenAI error-code taxonomy and CodexloopError hierarchy."""

from __future__ import annotations

import pytest

from vibey.domain.codexloop.models.auth_error import AuthError
from vibey.domain.codexloop.models.budget_exceeded import BudgetExceeded
from vibey.domain.codexloop.models.capacity_error import CapacityError
from vibey.domain.codexloop.models.codex_binary_error import CodexBinaryError
from vibey.domain.codexloop.models.codex_protocol_error import CodexProtocolError
from vibey.domain.codexloop.models.codexloop_error import CodexloopError
from vibey.domain.codexloop.models.configuration_error import ConfigurationError
from vibey.domain.codexloop.models.error_class import ErrorClass
from vibey.domain.codexloop.models.wait_deadline_exceeded import WaitDeadlineExceeded
from vibey.domain.codexloop.services.error_codes import ErrorCodes

CODE_TABLE: list[tuple[str, ErrorClass]] = [
    ("insufficient_quota", ErrorClass.QUOTA),
    ("credit_balance_exhausted", ErrorClass.QUOTA),
    ("usage_not_included", ErrorClass.QUOTA),
    ("usage_limit_reached", ErrorClass.WINDOW),
    ("rate_limit_exceeded", ErrorClass.THROTTLE),
    ("slow_down", ErrorClass.THROTTLE),
    ("server_is_overloaded", ErrorClass.TRANSIENT),
    ("invalid_api_key", ErrorClass.AUTH),
    ("token_expired", ErrorClass.AUTH),
    ("refresh_token_expired", ErrorClass.AUTH),
    ("refresh_token_reused", ErrorClass.AUTH),
    ("refresh_token_invalidated", ErrorClass.AUTH),
    ("context_length_exceeded", ErrorClass.FATAL),
    ("invalid_prompt", ErrorClass.FATAL),
]

RETRYABLE_SETS = (ErrorCodes.WINDOW_CODES, ErrorCodes.THROTTLE_CODES, ErrorCodes.TRANSIENT_CODES)


@pytest.mark.parametrize(("code", "expected"), CODE_TABLE)
def test_classify_code_maps_known_codes(code: str, expected: ErrorClass) -> None:
    assert ErrorCodes.classify_code(code, None) == expected


@pytest.mark.parametrize(("type_", "expected"), CODE_TABLE)
def test_classify_code_consults_type_when_code_absent(type_: str, expected: ErrorClass) -> None:
    assert ErrorCodes.classify_code(None, type_) == expected


def test_classify_code_unknown_falls_through() -> None:
    assert ErrorCodes.classify_code("totally_unknown_code", None) == ErrorClass.UNKNOWN
    assert ErrorCodes.classify_code(None, "totally_unknown_type") == ErrorClass.UNKNOWN
    assert ErrorCodes.classify_code(None, None) == ErrorClass.UNKNOWN


def test_classify_code_prefers_code_over_type() -> None:
    assert ErrorCodes.classify_code("insufficient_quota", "usage_limit_reached") == ErrorClass.QUOTA
    assert (
        ErrorCodes.classify_code("rate_limit_exceeded", "insufficient_quota") == ErrorClass.THROTTLE
    )


def test_quota_and_auth_disjoint_from_every_retryable_set() -> None:
    for non_retryable in (ErrorCodes.QUOTA_CODES, ErrorCodes.AUTH_CODES):
        for retryable in RETRYABLE_SETS:
            assert non_retryable.isdisjoint(retryable)


def test_taxonomy_sets_are_frozen() -> None:
    for codes in (
        ErrorCodes.QUOTA_CODES,
        ErrorCodes.AUTH_CODES,
        ErrorCodes.WINDOW_CODES,
        ErrorCodes.THROTTLE_CODES,
        ErrorCodes.TRANSIENT_CODES,
        ErrorCodes.FATAL_CODES,
    ):
        assert isinstance(codes, frozenset)


@pytest.mark.parametrize(
    ("exc_type",),
    [
        (ConfigurationError,),
        (CapacityError,),
        (AuthError,),
        (CodexBinaryError,),
        (CodexProtocolError,),
        (BudgetExceeded,),
        (WaitDeadlineExceeded,),
    ],
)
def test_exception_hierarchy(exc_type: type[CodexloopError]) -> None:
    err = exc_type("boom")
    assert isinstance(err, CodexloopError)
    assert isinstance(err, Exception)
    assert str(err) == "boom"
