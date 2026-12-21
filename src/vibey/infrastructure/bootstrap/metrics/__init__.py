# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Aggregate library metrics for /api/metrics endpoints.

Soft-imports every contributor so apps without certain extras still get a
useful response — missing modules just don't add their section.
"""

from __future__ import annotations

from typing import Any

from vibey.infrastructure.bootstrap.counters import counter_snapshot
from vibey.infrastructure.bootstrap.tracing.latency import latency_snapshot


def build_metrics_snapshot() -> dict[str, Any]:
    """Aggregate known metrics into a single dict."""
    snap: dict[str, Any] = {
        "latency": latency_snapshot(),
        "alert_counters": counter_snapshot(),
    }
    try:
        from vibey.infrastructure.bootstrap.openai import usage_snapshot

        snap["ai_usage"] = usage_snapshot()
    except Exception:
        pass
    try:
        from vibey.infrastructure.bootstrap.bootstrap import bootstrap_initialized

        snap["bootstrap_initialized"] = bootstrap_initialized()
    except Exception:
        pass
    try:
        from vibey.infrastructure.bootstrap.heartbeat import _last_settle_age_seconds

        snap["last_sb_settle_age_seconds"] = _last_settle_age_seconds()
    except Exception:
        pass
    return snap


__all__ = ["build_metrics_snapshot"]
