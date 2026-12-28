# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.heartbeat``."""

from __future__ import annotations

import threading
import time

import pytest

from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat


@pytest.fixture(autouse=True)
def _reset() -> None:
    Heartbeat.reset_state()


def test_record_iteration_updates_metrics() -> None:
    Heartbeat.record_consumer_iteration()
    snap = Heartbeat.metrics_snapshot()
    assert snap["last_consumer_iteration_age_seconds"] is not None
    assert snap["last_consumer_iteration_age_seconds"] < 1.0


def test_record_settled_updates_metrics() -> None:
    Heartbeat.record_message_settled()
    snap = Heartbeat.metrics_snapshot()
    assert snap["last_sb_settle_age_seconds"] is not None


def test_start_heartbeat_emits_tick(caplog: pytest.LogCaptureFixture) -> None:
    stop = threading.Event()
    thread = Heartbeat.start_heartbeat(stop, interval_seconds=0.1)
    try:
        with caplog.at_level("INFO", logger="vibey.infrastructure.bootstrap.services.heartbeat"):
            time.sleep(0.3)
    finally:
        stop.set()
        thread.join(timeout=1.0)
    assert any("heartbeat" in r.message.lower() for r in caplog.records)


def test_start_heartbeat_disabled_when_zero_interval() -> None:
    stop = threading.Event()
    thread = Heartbeat.start_heartbeat(stop, interval_seconds=0)
    # Returns an already-joined inert thread
    assert not thread.is_alive()


def test_start_heartbeat_custom_snapshot_fn() -> None:
    captured: list[dict] = []

    def snap_fn() -> dict:
        captured.append({"called": True})
        return {"latency_snapshot": {"op1": {"p95": 1.5, "errors": 2}}, "counters": {"x": 1}}

    stop = threading.Event()
    thread = Heartbeat.start_heartbeat(stop, interval_seconds=0.05, snapshot_fn=snap_fn)
    try:
        time.sleep(0.15)
    finally:
        stop.set()
        thread.join(timeout=1.0)
    assert captured


def test_start_consumer_watchdog_fires_after_silence(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher
    from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat

    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(lambda *a: None, recipients=["ops@example.com"])
    Heartbeat.record_consumer_iteration()
    # Make this iteration appear ancient by clobbering the timestamp
    from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat

    with Heartbeat._state_lock:
        Heartbeat._last_consumer_iteration_at = 1.0  # very old monotonic value

    stop = threading.Event()
    thread = Heartbeat.start_consumer_watchdog(
        stop,
        interval_seconds=0.05,
        silence_threshold_seconds=0.0,
        resilence_window_seconds=10.0,
    )
    try:
        time.sleep(0.2)
    finally:
        stop.set()
        thread.join(timeout=1.0)
    pending = Dispatcher.drain_pending_alerts()
    matched = [p for p in pending if p.dedup_key == "watchdog:consumer_silent"]
    assert matched
    Dispatcher.reset_state()


class _Ticks(threading.Event):
    """A stop event that lets the loop tick `count` times and then stops it, with no clock."""

    def __init__(self, count: int) -> None:
        super().__init__()
        self.left = count

    def wait(self, timeout: float | None = None) -> bool:
        self.left -= 1
        return self.left < 0


def _watch(ages: list[float | None], *, threshold: float) -> None:
    """Run the watchdog for exactly one tick per age."""
    thread = Heartbeat.start_consumer_watchdog(
        _Ticks(len(ages)),
        interval_seconds=1.0,
        silence_threshold_seconds=threshold,
        resilence_window_seconds=3600.0,
        iteration_age=iter(ages).__next__,
    )
    thread.join(timeout=10.0)
    assert not thread.is_alive()


def test_the_watchdog_is_quiet_before_the_first_iteration_and_while_it_progresses() -> None:
    _watch([None, 5.0], threshold=10.0)

    assert Heartbeat._last_watchdog_alert_at == 0.0


def test_the_watchdog_says_a_lasting_silence_once_per_window(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

    Dispatcher.reset_state()
    with caplog.at_level("WARNING", logger="vibey.infrastructure.bootstrap.services.heartbeat"):
        _watch([99.0, 99.0], threshold=10.0)
    Dispatcher.reset_state()

    said = [r for r in caplog.records if r.message == "SB consumer loop has not progressed"]
    assert len(said) == 1


def test_start_consumer_watchdog_disabled() -> None:
    from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat

    stop = threading.Event()
    thread = Heartbeat.start_consumer_watchdog(stop, interval_seconds=0)
    assert not thread.is_alive()


def test_start_background_monitors(monkeypatch: pytest.MonkeyPatch) -> None:
    from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat

    monkeypatch.setenv("HEARTBEAT_INTERVAL_SECONDS", "0.05")
    monkeypatch.setenv("WATCHDOG_INTERVAL_SECONDS", "0.05")
    stop = threading.Event()
    threads = Heartbeat.start_background_monitors(stop)
    try:
        assert len(threads) == 2
        time.sleep(0.1)
    finally:
        stop.set()
        for t in threads:
            t.join(timeout=1.0)


def test_start_background_monitors_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat

    monkeypatch.setenv("HEARTBEAT_INTERVAL_SECONDS", "0")
    monkeypatch.setenv("WATCHDOG_INTERVAL_SECONDS", "0")
    stop = threading.Event()
    threads = Heartbeat.start_background_monitors(stop)
    assert threads == []


def test_reset_state_refuses_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AZURE_BOOTSTRAP_ALLOW_RESET", raising=False)
    with pytest.raises(RuntimeError):
        Heartbeat.reset_state()
