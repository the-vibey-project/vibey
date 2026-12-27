# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.services._latency_samples import _LatencySamples
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.metrics_interface import MetricsInterface


class Metrics(MetricsInterface):
    """Aggregate library metrics for /api/metrics endpoints.

    Soft-imports every contributor so apps without certain extras still get a
    useful response — missing modules just don't add their section.
    """

    @staticmethod
    def build_metrics_snapshot() -> dict[str, Any]:
        """Aggregate known metrics into a single dict."""
        snap: dict[str, Any] = {
            "latency": _LatencySamples.latency_snapshot(),
            "alert_counters": Counters.counter_snapshot(),
        }
        try:
            from vibey.infrastructure.bootstrap.services.openai import Openai

            snap["ai_usage"] = Openai.usage_snapshot()
        except Exception:
            pass
        try:
            from vibey.infrastructure.bootstrap.services.bootstrap_bootstrap import (
                BootstrapBootstrap,
            )

            snap["bootstrap_initialized"] = BootstrapBootstrap.bootstrap_initialized()
        except Exception:
            pass
        try:
            from vibey.infrastructure.bootstrap.services.heartbeat import Heartbeat

            snap["last_sb_settle_age_seconds"] = Heartbeat._last_settle_age_seconds()
        except Exception:
            pass
        return snap
