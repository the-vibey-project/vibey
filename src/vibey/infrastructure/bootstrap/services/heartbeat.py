# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from vibey.infrastructure.bootstrap.services._latency_samples import _LatencySamples
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.heartbeat_interface import (
    HeartbeatInterface,
)


class Heartbeat(HeartbeatInterface):
    """Background heartbeat + worker-progress watchdog.

    The heartbeat thread emits a periodic INFO log with the latency + counter
    snapshot so ops dashboards have a baseline pulse. The watchdog fires an
    ERROR alert when ``record_consumer_iteration()`` hasn't been called within
    the silence threshold — useful for any worker loop (Service Bus consumer,
    Kafka consumer, polling job).
    """

    _state_lock = threading.Lock()

    _last_message_settled_at: float = 0.0

    _last_consumer_iteration_at: float = 0.0

    _last_watchdog_alert_at: float = 0.0

    _logger = logging.getLogger(__name__)

    @staticmethod
    def _env_float(name: str, default: float) -> float:
        raw = os.environ.get(name)
        if raw is None or raw == "":
            return default
        try:
            return float(raw)
        except ValueError:
            return default

    @staticmethod
    def record_message_settled(lock: AbstractContextManager[Any] | None = None) -> None:
        """Stamp the last-settled time. Best-effort, never raises."""
        pass
        try:
            with lock or Heartbeat._state_lock:
                Heartbeat._last_message_settled_at = time.monotonic()
        except Exception:
            pass

    @staticmethod
    def record_consumer_iteration(lock: AbstractContextManager[Any] | None = None) -> None:
        """Stamp the last-iteration time. Best-effort, never raises."""
        pass
        try:
            with lock or Heartbeat._state_lock:
                Heartbeat._last_consumer_iteration_at = time.monotonic()
            if Heartbeat._logger.isEnabledFor(logging.DEBUG):
                Heartbeat._logger.debug("consumer_iteration recorded")
        except Exception:
            pass

    @staticmethod
    def _last_settle_age_seconds() -> float | None:
        with Heartbeat._state_lock:
            if Heartbeat._last_message_settled_at == 0.0:
                return None
            return time.monotonic() - Heartbeat._last_message_settled_at

    @staticmethod
    def _last_iteration_age_seconds() -> float | None:
        with Heartbeat._state_lock:
            if Heartbeat._last_consumer_iteration_at == 0.0:
                return None
            return time.monotonic() - Heartbeat._last_consumer_iteration_at

    @staticmethod
    def _default_snapshot() -> dict[str, Any]:
        return {
            "latency_snapshot": _LatencySamples.latency_snapshot(),
            "counters": Counters.counter_snapshot(),
        }

    @staticmethod
    def metrics_snapshot() -> dict[str, Any]:
        """For /api/metrics endpoints."""
        return {
            "last_sb_settle_age_seconds": Heartbeat._last_settle_age_seconds(),
            "last_consumer_iteration_age_seconds": Heartbeat._last_iteration_age_seconds(),
        }

    @staticmethod
    def _make_inert_thread(name: str) -> threading.Thread:
        """Return a thread that has finished. Useful when an interval is disabled."""
        t = threading.Thread(target=lambda: None, name=name, daemon=True)
        t.start()
        t.join()
        return t

    @staticmethod
    def start_heartbeat(
        stop_event: threading.Event,
        *,
        interval_seconds: float | None = None,
        snapshot_fn: Callable[[], dict[str, Any]] | None = None,
    ) -> threading.Thread:
        """Spawn a daemon thread emitting periodic heartbeat logs.

        Returns the thread (or an already-finished placeholder when disabled).
        """
        if interval_seconds is None:
            interval_seconds = Heartbeat._env_float("HEARTBEAT_INTERVAL_SECONDS", 300.0)
        if interval_seconds <= 0:
            return Heartbeat._make_inert_thread("vibey-bootstrap-heartbeat-disabled")

        started = time.monotonic()
        snap_fn = snapshot_fn or Heartbeat._default_snapshot

        def _loop() -> None:
            while not stop_event.wait(interval_seconds):
                try:
                    snap = snap_fn()
                    latency = snap.get("latency_snapshot", {}) or {}
                    counters = snap.get("counters", {}) or {}
                    top_slow = sorted(
                        latency.items(),
                        key=lambda kv: kv[1].get("p95", 0.0),
                        reverse=True,
                    )[:5]
                    top_errors = sorted(
                        latency.items(),
                        key=lambda kv: kv[1].get("errors", 0),
                        reverse=True,
                    )[:5]
                    Heartbeat._logger.info(
                        "Pipeline heartbeat",
                        extra={
                            "operation": "heartbeat_tick",
                            "uptime_seconds": int(time.monotonic() - started),
                            "operation_count": len(latency),
                            "top_slow_p95": {k: v.get("p95", 0.0) for k, v in top_slow},
                            "top_error_ops": {k: v.get("errors", 0) for k, v in top_errors},
                            "alert_counters": counters,
                            "last_sb_settle_age_seconds": Heartbeat._last_settle_age_seconds(),
                        },
                    )
                except Exception as exc:  # noqa: BLE001
                    Heartbeat._logger.exception("heartbeat tick failed")
                    try:
                        from vibey.infrastructure.bootstrap.models.alert_severity import (
                            AlertSeverity,
                        )
                        from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

                        Dispatcher.alert_dev_team(
                            AlertSeverity.WARN,
                            subject=f"Heartbeat tick failed: {type(exc).__name__}",
                            context={"error": str(exc)[:500]},
                            dedup_key=f"heartbeat_tick:{type(exc).__name__}",
                        )
                    except Exception:
                        pass

        t = threading.Thread(target=_loop, name="vibey-bootstrap-heartbeat", daemon=True)
        t.start()
        return t

    @staticmethod
    def start_consumer_watchdog(
        stop_event: threading.Event,
        *,
        interval_seconds: float | None = None,
        silence_threshold_seconds: float | None = None,
        resilence_window_seconds: float | None = None,
        iteration_age: Callable[[], float | None] | None = None,
    ) -> threading.Thread:
        """Spawn a daemon thread that alerts when consumer iteration stalls.

        The default ``resilence_window`` (1 hour) is intentionally longer than
        the alerts dispatcher's 10-min dedup so sustained incidents page hourly,
        not every 10 minutes.
        """
        if interval_seconds is None:
            interval_seconds = Heartbeat._env_float("WATCHDOG_INTERVAL_SECONDS", 60.0)
        if silence_threshold_seconds is None:
            silence_threshold_seconds = Heartbeat._env_float("WATCHDOG_SB_SILENCE_SECONDS", 1800.0)
        if resilence_window_seconds is None:
            resilence_window_seconds = Heartbeat._env_float("WATCHDOG_RESILENCE_SECONDS", 3600.0)
        if interval_seconds <= 0:
            return Heartbeat._make_inert_thread("vibey-bootstrap-watchdog-disabled")

        def _loop() -> None:
            pass
            while not stop_event.wait(interval_seconds):
                try:
                    age = (iteration_age or Heartbeat._last_iteration_age_seconds)()
                    if age is None or age <= silence_threshold_seconds:
                        continue
                    now = time.monotonic()
                    with Heartbeat._state_lock:
                        last_alert = Heartbeat._last_watchdog_alert_at
                    if last_alert != 0.0 and (now - last_alert) < resilence_window_seconds:
                        continue
                    Heartbeat._logger.warning(
                        "SB consumer loop has not progressed",
                        extra={
                            "operation": "watchdog_tick",
                            "silence_seconds": int(age),
                            "threshold_seconds": silence_threshold_seconds,
                        },
                    )
                    try:
                        from vibey.infrastructure.bootstrap.models.alert_severity import (
                            AlertSeverity,
                        )
                        from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

                        Dispatcher.alert_dev_team(
                            AlertSeverity.ERROR,
                            subject="SB consumer silent — consumer loop is not progressing",
                            context={
                                "silence_seconds": int(age),
                                "threshold_seconds": silence_threshold_seconds,
                                "last_sb_settle_age_seconds": Heartbeat._last_settle_age_seconds(),
                            },
                            dedup_key="watchdog:consumer_silent",
                        )
                    except Exception:
                        pass
                    with Heartbeat._state_lock:
                        Heartbeat._last_watchdog_alert_at = now
                except Exception:
                    Heartbeat._logger.exception("watchdog tick failed")

        t = threading.Thread(target=_loop, name="vibey-bootstrap-watchdog", daemon=True)
        t.start()
        return t

    @staticmethod
    def start_background_monitors(stop_event: threading.Event) -> list[threading.Thread]:
        """Spawn both heartbeat + watchdog with env defaults."""
        threads: list[threading.Thread] = []
        if Heartbeat._env_float("HEARTBEAT_INTERVAL_SECONDS", 300.0) > 0:
            threads.append(Heartbeat.start_heartbeat(stop_event))
        if Heartbeat._env_float("WATCHDOG_INTERVAL_SECONDS", 60.0) > 0:
            threads.append(Heartbeat.start_consumer_watchdog(stop_event))
        return threads

    @staticmethod
    def reset_state() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        if os.environ.get("AZURE_BOOTSTRAP_ALLOW_RESET") != "1":
            raise RuntimeError("reset_state is test-only — set AZURE_BOOTSTRAP_ALLOW_RESET=1")
        pass
        with Heartbeat._state_lock:
            Heartbeat._last_message_settled_at = 0.0
            Heartbeat._last_consumer_iteration_at = 0.0
            Heartbeat._last_watchdog_alert_at = 0.0
