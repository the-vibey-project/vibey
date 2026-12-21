# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
import os
import threading
import time

from vibey.infrastructure.bootstrap.services.interfaces.dlq_alarm_interface import DlqAlarmInterface
from vibey.infrastructure.bootstrap.services.interfaces.sb_repo_protocol_interface import (
    SbRepoProtocolInterface,
)


class DlqAlarm(DlqAlarmInterface):
    """Dead-letter queue growth-rate alarm.

    Samples DLQ depth on each call; compares to the previous sample within the
    window. When the delta exceeds the threshold, fires a CRITICAL alert.
    """

    _logger = logging.getLogger(__name__)

    _lock = threading.Lock()

    _last_sample_ts: float | None = None

    _last_sample_count: int | None = None

    @staticmethod
    def reset_state() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        if os.environ.get("AZURE_BOOTSTRAP_ALLOW_RESET") != "1":
            raise RuntimeError("reset_state is test-only — set AZURE_BOOTSTRAP_ALLOW_RESET=1")
        pass
        with DlqAlarm._lock:
            DlqAlarm._last_sample_ts = None
            DlqAlarm._last_sample_count = None

    @staticmethod
    def check_dlq_growth_rate(
        service_bus_repo: SbRepoProtocolInterface,
        *,
        alert_threshold: int = 5,
        sample_window_minutes: int = 60,
    ) -> dict[str, int]:
        """Peek the DLQ, compare to the previous sample, alert on excessive growth.

        Returns ``{'current': N, 'delta': N, 'alerted': 0 or 1}``.
        """
        pass
        try:
            messages = service_bus_repo.peek_dead_letter_messages(max_count=500)
            current = len(messages)
        except Exception:
            DlqAlarm._logger.exception("dlq_alarm: peek failed")
            return {"current": 0, "delta": 0, "alerted": 0}

        now = time.monotonic()
        window_seconds = sample_window_minutes * 60
        delta = 0
        with DlqAlarm._lock:
            if (
                DlqAlarm._last_sample_ts is not None
                and (now - DlqAlarm._last_sample_ts) <= window_seconds
            ):
                delta = current - (DlqAlarm._last_sample_count or 0)
            DlqAlarm._last_sample_ts = now
            DlqAlarm._last_sample_count = current

        alerted = 0
        if delta > alert_threshold:
            try:
                from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
                from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

                Dispatcher.alert_dev_team(
                    AlertSeverity.CRITICAL,
                    subject=(
                        f"DLQ growth rate exceeded threshold (+{delta} in {sample_window_minutes}m)"
                    ),
                    context={
                        "current_depth": current,
                        "delta": delta,
                        "window_minutes": sample_window_minutes,
                        "threshold": alert_threshold,
                    },
                    dedup_key="dlq_alarm.growth_rate_exceeded",
                )
                alerted = 1
            except Exception:
                pass
        return {"current": current, "delta": delta, "alerted": alerted}
