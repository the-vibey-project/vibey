# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.decorators``."""

from __future__ import annotations

import asyncio
import logging
import time

import pytest

from vibey.infrastructure.bootstrap.services._latency_samples import _LatencySamples
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.decorators import Decorators
from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher


@pytest.fixture(autouse=True)
def _reset() -> None:
    _LatencySamples.reset_latency_state()
    Dispatcher.reset_state()
    Counters._reset_counters()


def test_sync_records_latency() -> None:
    @Decorators.traced(operation="t.sync_records")
    def f() -> int:
        return 1

    f()
    snap = _LatencySamples.latency_snapshot()
    assert snap["t.sync_records"]["count"] == 1
    assert snap["t.sync_records"]["errors"] == 0


def test_async_records_latency() -> None:
    @Decorators.traced(operation="t.async_records")
    async def f() -> int:
        return 1

    asyncio.run(f())
    snap = _LatencySamples.latency_snapshot()
    assert snap["t.async_records"]["count"] == 1


def test_records_error_path() -> None:
    @Decorators.traced(operation="t.error_path")
    def f() -> None:
        raise ValueError("boom")

    with pytest.raises(ValueError):
        f()
    snap = _LatencySamples.latency_snapshot()
    assert snap["t.error_path"]["count"] == 1
    assert snap["t.error_path"]["errors"] == 1


def test_skips_arg_serialization_when_debug_off(caplog: pytest.LogCaptureFixture) -> None:
    """When DEBUG is off, the decorator must NOT invoke heavy ``__repr__``."""
    seen_repr_calls: list[str] = []

    class Heavy:
        def __repr__(self) -> str:
            seen_repr_calls.append("touched")
            return "<heavy>"

    @Decorators.traced(operation="t.no_arg_render")
    def f(obj: Heavy) -> int:
        return 1

    # logger.isEnabledFor(DEBUG) must be False — set caller logger to INFO.
    logging.getLogger(f.__module__).setLevel(logging.INFO)
    f(Heavy())
    assert seen_repr_calls == []


def test_sensitive_args_masked(caplog: pytest.LogCaptureFixture) -> None:
    @Decorators.traced(operation="t.masking", sensitive_args=("password",))
    def f(user: str, password: str) -> int:
        return 1

    logger = logging.getLogger(f.__module__)
    logger.setLevel(logging.DEBUG)
    with caplog.at_level(logging.DEBUG, logger=f.__module__):
        f("alice", password="hunter2")
    assert "hunter2" not in caplog.text


def test_alert_on_error_fires() -> None:
    received: list[tuple[list[str], str, str]] = []

    def sender(recipients: list[str], subject: str, body: str) -> None:
        received.append((recipients, subject, body))

    Dispatcher.register_dispatcher(sender, recipients=["ops@example.com"])

    @Decorators.traced(operation="t.alert_on_err", alert_on_error="critical")
    def f() -> None:
        raise RuntimeError("nope")

    with pytest.raises(RuntimeError):
        f()
    assert len(received) == 1
    assert "t.alert_on_err failed: RuntimeError" in received[0][1]


def test_slow_threshold_fires_warn(caplog: pytest.LogCaptureFixture) -> None:
    """WARN-severity alerts are log-only by spec; verify via counter + log."""

    @Decorators.traced(operation="t.slow_warn", slow_threshold_seconds=0.001)
    def f() -> None:
        time.sleep(0.02)

    with caplog.at_level(
        logging.WARNING, logger="vibey.infrastructure.bootstrap.services.dispatcher"
    ):
        f()
    # Latency was still recorded with slow=True
    snap = _LatencySamples.latency_snapshot()
    assert snap["t.slow_warn"]["slow"] == 1
    # WARN counter ticked
    assert Counters.counter_snapshot().get("alerts.warn", 0) >= 1
    # The slow-budget log line fired
    assert any("slow:" in r.message or "slow: " in r.message for r in caplog.records)


def test_entry_extra_carries_call_args_only_when_there_are_some() -> None:
    from vibey.infrastructure.bootstrap.services.decorators import Decorators

    assert Decorators._build_entry_extra("op", "t1", None) == {"operation": "op", "trace_id": "t1"}
    assert Decorators._build_entry_extra("op", "t1", {"a": "1"}) == {
        "operation": "op",
        "trace_id": "t1",
        "call_args": {"a": "1"},
    }


def test_async_exit_log_leaves_the_result_out_unless_asked(
    caplog: pytest.LogCaptureFixture,
) -> None:
    @Decorators.traced(operation="t.async_quiet_result")
    async def f() -> str:
        return "secret-result"

    logging.getLogger(f.__module__).setLevel(logging.DEBUG)
    with caplog.at_level(logging.DEBUG, logger=f.__module__):
        assert asyncio.run(f()) == "secret-result"

    exits = [r for r in caplog.records if "ok in" in r.getMessage()]
    assert len(exits) == 1
    assert not hasattr(exits[0], "result")
    assert "secret-result" not in caplog.text
