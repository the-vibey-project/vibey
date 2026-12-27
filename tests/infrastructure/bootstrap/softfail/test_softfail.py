# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.soft_fail_result``."""

from __future__ import annotations

import pytest

from vibey.infrastructure.bootstrap.models.invalid_message_error import InvalidMessageError
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher
from vibey.infrastructure.bootstrap.services.soft_fail_result import SoftFailResult


@pytest.fixture(autouse=True)
def _reset() -> None:
    Counters._reset_counters()
    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(lambda *a: None, recipients=["ops@example.com"])


def test_returns_fallback_on_caught() -> None:
    def fn() -> int:
        raise ValueError("boom")

    result = SoftFailResult.soft_fail_with(
        fn,
        fallback=42,
        operation="t.x",
        alert_severity=None,
    )
    assert result.degraded is True
    assert result.value == 42
    assert result.reason == "ValueError"


def test_returns_value_on_success() -> None:
    def fn() -> int:
        return 7

    result = SoftFailResult.soft_fail_with(fn, fallback=42, operation="t.x", alert_severity=None)
    assert result.degraded is False
    assert result.value == 7
    assert result.exception is None


def test_re_raises_unrecoverable_by_default() -> None:
    def fn() -> None:
        raise InvalidMessageError("poison")

    with pytest.raises(InvalidMessageError):
        SoftFailResult.soft_fail_with(fn, fallback=42, operation="t.x", alert_severity=None)


def test_unrecoverable_swallowed_when_opted_out() -> None:
    def fn() -> None:
        raise InvalidMessageError("poison")

    result = SoftFailResult.soft_fail_with(
        fn,
        fallback=99,
        operation="t.x",
        alert_severity=None,
        re_raise_unrecoverable=False,
    )
    assert result.degraded is True
    assert result.value == 99


def test_fallback_fn_receives_exception() -> None:
    captured: list[BaseException] = []

    def fallback(exc: BaseException) -> str:
        captured.append(exc)
        return "from-fn"

    def fn() -> str:
        raise RuntimeError("x")

    result = SoftFailResult.soft_fail_with(
        fn,
        fallback="default",
        fallback_fn=fallback,
        operation="t.x",
        alert_severity=None,
    )
    assert result.value == "from-fn"
    assert len(captured) == 1
    assert isinstance(captured[0], RuntimeError)


def test_bumps_counter() -> None:
    def fn() -> None:
        raise ValueError("x")

    SoftFailResult.soft_fail_with(
        fn, fallback=None, operation="t.x", counter_name="t.failed", alert_severity=None
    )
    assert Counters.counter_snapshot().get("t.failed", 0) == 1


def test_fires_alert() -> None:
    def fn() -> None:
        raise ValueError("x")

    SoftFailResult.soft_fail_with(fn, fallback=None, operation="t.alert", alert_severity="error")
    pending = Dispatcher.drain_pending_alerts()
    matched = [p for p in pending if "soft_fail" in p.dedup_key]
    assert matched


def test_ctx_marks_degraded() -> None:
    with SoftFailResult.soft_fail(operation="t.ctx", alert_severity=None) as ctx:
        raise ValueError("oops")
    assert ctx["degraded"] is True
    assert ctx["reason"] == "ValueError"


def test_ctx_passes_through_when_no_exception() -> None:
    with SoftFailResult.soft_fail(operation="t.ctx", alert_severity=None) as ctx:
        ctx["whatever"] = "yes"
    assert ctx["degraded"] is False
    assert ctx["whatever"] == "yes"


def test_ctx_re_raises_unrecoverable() -> None:
    with (
        pytest.raises(InvalidMessageError),
        SoftFailResult.soft_fail(operation="t.ctx", alert_severity=None),
    ):
        raise InvalidMessageError("poison")
